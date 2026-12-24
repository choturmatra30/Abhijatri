"""Budget plan and the planned-versus-actual comparison (Features/Cost-Splitter-System-Design.md 13.9, 16).

The Cost Splitter never estimates (constraint 6): a plan is a typed range (``MANUAL``), the tour's range
(``TOUR_RANGE``) or a **copy** of a saved Trip Brief's estimate (``TRIP_BRIEF``), read once through
``planner.briefs.owned`` by its owner. The planner engine is never called, its rules are untouched, and a
brief's notes and contacts are never read. Arithmetic is exact ``Decimal``; actuals come from paisa.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.ledgers import engine, feed, policy, tour_link
from app.ledgers.models import LedgerExpense, LedgerExpenseShare, LedgerParticipant, utcnow
from app.ledgers.service import Actor, _check_version, _writable, invalid, load_state

# 16.4: comparison groups; Transport is one group because migrated tour rows cannot say which kind.
GROUPS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("transport", "যাতায়াত", "Transport", ("intercity_transport", "local_transport", "TRANSPORT")),
    ("accommodation", "থাকার জায়গা", "Accommodation", ("accommodation", "STAY")),
    ("food", "খাবার", "Food", ("food", "FOOD")),
    ("entry", "প্রবেশ ফি ও অনুমতি", "Entry fees and permits", ("entry_fee", "guide_permit", "ENTRY")),
    ("activity", "কার্যক্রম", "Activities", ("activity",)),
    ("other", "অন্যান্য", "Other", ("other", "OTHER")),
)
GROUP_OF = {category: key for key, _, _, categories in GROUPS for category in categories}
CENT = Decimal("0.01")


def _days(actor: Actor) -> int | None:
    ledger = actor.ledger
    if ledger.start_date is None or ledger.end_date is None:
        return None
    return (ledger.end_date - ledger.start_date).days + 1


def _money_decimal(value: Any, field_name: str) -> int:
    try:
        return engine.parse_money(value, field_name)
    except engine.InputError as error:
        raise invalid(error.field, error.code) from error


def apply_plan(session: Session, actor: Actor, body: Any, *, creating: bool = False) -> None:
    """``PUT /ledgers/{id}/plan`` (12.10) and the plan of ``POST /ledgers``."""
    ledger = actor.ledger
    prefix = "plan." if creating else ""
    policy.require(actor.role, "plan.set")
    _writable(actor)
    if not creating:
        _check_version(ledger.version, body.expected_version)
    snapshot: dict[str, Any] | None = None
    basis = low = high = party = None
    brief_id = rules_version = catalogue_version = None
    if body.source == "NONE":
        pass
    elif body.source == "MANUAL":
        basis = body.basis or "PER_PERSON_PER_DAY"  # CS-05 default
        if body.min is None:
            raise invalid(prefix + "min", "REQUIRED")
        if body.max is None:
            raise invalid(prefix + "max", "REQUIRED")
        low = _money_decimal(body.min, prefix + "min")
        high = _money_decimal(body.max, prefix + "max")
        if high < low:
            raise invalid(prefix + "max", "BELOW_MINIMUM")
        party = body.party_size
    elif body.source == "TOUR_RANGE":
        if ledger.kind != "TOUR" or ledger.tour_id is None:
            raise invalid(prefix + "source")
        tour_low, tour_high = tour_link.tour_range(session, ledger.tour_id)
        if not tour_low or not tour_high:
            raise invalid(prefix + "source", "REQUIRED")
        basis, low, high = "PER_PERSON_PER_DAY", int(tour_low) * 100, int(tour_high) * 100
    else:
        if body.brief_id is None:
            raise invalid(prefix + "brief_id", "REQUIRED")
        from app.planner import briefs  # the only planner function the splitter calls (16.1)

        brief = briefs.owned(session, actor.user_id, body.brief_id)  # someone else's brief is 404
        if ledger.kind == "TOUR" and ledger.tour_id is not None and brief.destination_id not in tour_link.destination_ids(session, ledger.tour_id):
            raise invalid(prefix + "brief_id", "DESTINATION_NOT_IN_TOUR")
        snapshot = dict(brief.estimate or {})  # the estimate only: never notes or contacts
        if not (snapshot.get("total") or {}).get("expected"):
            raise invalid(prefix + "brief_id", "INVALID_VALUE")
        basis, brief_id = "GROUP_PER_TRIP", brief.id
        rules_version, catalogue_version = brief.rules_version, brief.catalogue_version
    if basis == "PER_PERSON_PER_DAY" and _days(actor) is None:
        raise invalid(prefix + "basis", "DATES_REQUIRED")
    ledger.plan_source = None if body.source == "NONE" else body.source
    ledger.budget_basis = None if body.source in ("NONE", "TRIP_BRIEF") else basis
    ledger.budget_min_paisa, ledger.budget_max_paisa = (low, high) if body.source in ("MANUAL", "TOUR_RANGE") else (None, None)
    ledger.budget_party_size = party
    ledger.plan_snapshot, ledger.plan_brief_id = snapshot, brief_id
    ledger.plan_rules_version, ledger.plan_catalogue_version = rules_version, catalogue_version
    ledger.plan_linked_by = actor.me.id if body.source != "NONE" else None
    ledger.plan_linked_at = utcnow() if body.source != "NONE" else None
    ledger.version += 1
    feed.bump(session, ledger, "plan.changed", actor=actor.me.id, subject=ledger.id, payload={"source": ledger.plan_source})
    session.flush()


def _text(value: Decimal | None) -> str | None:
    return None if value is None else str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _range(low: Decimal | None, high: Decimal | None) -> dict[str, str | None] | None:
    if low is None or high is None:
        return None
    return {"low": _text(low), "high": _text(high)}


def _planner_decimal(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value)) if value is not None else None
    except InvalidOperation:
        return None


def comparison(session: Session, actor: Actor) -> dict[str, Any]:
    """``GET /ledgers/{id}/plan/comparison`` (12.10, 13.9)."""
    ledger = actor.ledger
    days = _days(actor)
    live = (LedgerExpense.ledger_id == ledger.id) & LedgerExpense.deleted_at.is_(None)
    total_paisa = int(session.scalar(select(func.coalesce(func.sum(LedgerExpense.amount_paisa), 0)).where(live)) or 0)
    sharing = int(
        session.scalar(
            select(func.count(func.distinct(LedgerExpenseShare.participant_id)))
            .join(LedgerExpense, LedgerExpense.id == LedgerExpenseShare.expense_id)
            .where(live, LedgerExpenseShare.share_paisa > 0)
        )
        or 0
    )
    active = int(session.scalar(select(func.count()).select_from(LedgerParticipant).where(LedgerParticipant.ledger_id == ledger.id, LedgerParticipant.left_at.is_(None))) or 0)
    state = load_state(session, ledger)
    mine = state.position(actor.me.id).share
    actual_total = Decimal(total_paisa) / 100
    warnings: list[str] = []
    if ledger.plan_source is None:
        return {"plan": None, "normalised": None, "actual": {"group_total": engine.paisa_text(total_paisa), "you": engine.paisa_text(mine)}, "remaining": None, "status": None, "by_category": None, "warnings": []}
    if ledger.plan_source == "TOUR_RANGE":
        party = active or sharing or 1
    else:
        party = ledger.budget_party_size or sharing or active or 1
    by_category: list[dict[str, Any]] | None = None
    expected: Decimal | None = None
    low: Decimal | None
    high: Decimal | None
    plan: dict[str, Any] = {"source": ledger.plan_source, "days": days, "party_size": party}
    if ledger.plan_source in ("MANUAL", "TOUR_RANGE"):
        low = Decimal(ledger.budget_min_paisa or 0) / 100
        high = Decimal(ledger.budget_max_paisa or 0) / 100
        basis = ledger.budget_basis or "PER_PERSON_PER_DAY"
        plan |= {"basis": basis, "min": _text(low), "max": _text(high)}
        if ledger.budget_party_size and sharing and ledger.budget_party_size != sharing:
            warnings.append("party_differs")
    else:
        snapshot = ledger.plan_snapshot or {}
        total = snapshot.get("total") or {}
        low, expected, high = (_planner_decimal(total.get("low")), _planner_decimal(total.get("expected")), _planner_decimal(total.get("high")))
        if low is None or high is None:
            low = high = expected
        basis = "GROUP_PER_TRIP"
        trip = snapshot.get("trip") or {}
        planned_party = trip.get("party") if isinstance(trip.get("party"), int) else None
        planned_days = trip.get("days") if isinstance(trip.get("days"), int) else None
        if planned_party:
            if ledger.budget_party_size is None:
                party = int(planned_party)
            if sharing and int(planned_party) != sharing:
                warnings.append("party_differs")
        plan["party_size"] = party
        if planned_days and days and planned_days != days:
            warnings.append("dates_differ")
        if snapshot.get("is_demo"):
            warnings.append("demo_data")
        plan |= {
            "basis": basis, "low": _text(low), "expected": _text(expected), "high": _text(high),
            "rules_version": ledger.plan_rules_version, "catalogue_version": ledger.plan_catalogue_version,
            "confidence": (snapshot.get("confidence") or {}).get("label"),
        }
        by_category = _by_category(session, ledger.id, snapshot)
    if low is None or high is None:
        raise ApiError("INTERNAL_ERROR")
    try:
        normal = engine.normalise(basis, low, high, days, party)
    except engine.InputError as error:
        raise invalid(error.field, error.code) from error
    status = engine.status_against(actual_total, normal.group_low, normal.group_high)
    return {
        "plan": plan,
        "normalised": {
            "group_total": _range(normal.group_low, normal.group_high),
            "per_person_trip": _range(normal.person_trip_low, normal.person_trip_high),
            "per_person_day": _range(normal.person_day_low, normal.person_day_high),
        },
        "actual": {
            "group_total": engine.paisa_text(total_paisa),
            "per_person_trip_average": _text(actual_total / party),
            "per_person_day_average": _text(actual_total / (party * days)) if days else None,
            "you": engine.paisa_text(mine),
        },
        "remaining": {"against_high": _text(normal.group_high - actual_total), "against_low": _text(normal.group_low - actual_total)},
        "status": status,
        "by_category": by_category,
        "warnings": warnings,
    }


def _by_category(session: Session, ledger_id: Any, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    planned: dict[str, list[Decimal]] = {key: [Decimal(0), Decimal(0), Decimal(0)] for key, *_ in GROUPS}
    for line in snapshot.get("lines") or []:
        group = GROUP_OF.get(str(line.get("category")), "other")
        cost = line.get("cost") or {}
        for index, name in enumerate(("low", "expected", "high")):
            planned[group][index] += _planner_decimal(cost.get(name)) or Decimal(0)
    actual: dict[str, int] = dict.fromkeys(planned, 0)
    for category, amount in session.execute(
        select(LedgerExpense.category, func.sum(LedgerExpense.amount_paisa)).where(LedgerExpense.ledger_id == ledger_id, LedgerExpense.deleted_at.is_(None)).group_by(LedgerExpense.category)
    ).tuples():
        actual[GROUP_OF.get(category, "other")] += int(amount)
    rows = []
    for key, bn, en, _ in GROUPS:
        low, expected, high = planned[key]
        rows.append({
            "group": key, "label": {"bn": bn, "en": en},
            "planned": {"low": _text(low), "expected": _text(expected), "high": _text(high)},
            "actual": engine.paisa_text(actual[key]),
            "difference": _text(Decimal(actual[key]) / 100 - expected),  # #267: spent minus the expected price
            "status": engine.status_against(Decimal(actual[key]) / 100, low, high) if high > 0 else ("above_range" if actual[key] > 0 else "within_range"),
        })
    return rows
