"""Phase 5 reports (Features/Cost-Splitter-System-Design.md 14.4, 16.6, 17 Phase 5, 7.1.3).

- ``csv_export``: every expense and confirmed settlement as a line with each participant's effect on their
  balance; the closing row equals the confirmed balances to the paisa (reconciles with the summary).
- ``charts``: totals by category group and by day, for the charts on the overview.
- ``feedback``: "Help improve estimates" after a ledger closes; every participant must agree, and the
  anonymised result (no names, no descriptions, whole BDT) is only a **candidate** for staff (16.6).
- ``link_tour``: a standalone ledger joins a tour its owner created (7.1.3).
"""

from __future__ import annotations

import csv
import io
import uuid
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.ledgers import candidates, engine, feed, policy, tour_link
from app.ledgers.models import (
    Ledger,
    LedgerExpense,
    LedgerFeedbackCandidate,
    LedgerParticipant,
    LedgerSettlement,
    utcnow,
)
from app.ledgers.plan import GROUP_OF, GROUPS, comparison
from app.ledgers.service import (
    Actor,
    _check_version,
    _rows_of,
    category_label,
    invalid,
    load_state,
    summary,
)
from app.models import Destination, DestinationStatus

_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: str) -> str:
    """Text cells cannot start a spreadsheet formula (CSV injection)."""
    return "'" + value if value.startswith(_FORMULA) else value


def csv_export(session: Session, actor: Actor) -> str:
    ledger = actor.ledger
    state = load_state(session, ledger)
    people = [p for p in state.participants if str(p.id) not in state.guardian_of]
    columns = [str(p.id) for p in people]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["type", "date", "description", "category", "amount_bdt", "split", *[_cell(state.names[p.id]) for p in people]])
    totals: dict[str, int] = defaultdict(int)
    expenses = list(session.scalars(select(LedgerExpense).where(LedgerExpense.ledger_id == ledger.id, LedgerExpense.deleted_at.is_(None)).order_by(LedgerExpense.incurred_on, LedgerExpense.created_at)))
    payers, shares = _rows_of(session, [e.id for e in expenses])
    for e in expenses:
        effect: dict[str, int] = defaultdict(int)
        for pid, paid in payers[e.id].items():
            effect[state.guardian_of.get(str(pid), str(pid))] += paid
        for pid, (share, _) in shares[e.id].items():
            effect[state.guardian_of.get(str(pid), str(pid))] -= share
        for key, value in effect.items():
            totals[key] += value
        label = category_label(e.category)["en"]
        writer.writerow(["expense", e.incurred_on.isoformat(), _cell(e.description), label, engine.paisa_text(e.amount_paisa), e.split_method, *[engine.paisa_text(effect.get(c, 0)) for c in columns]])
    for s in session.scalars(select(LedgerSettlement).where(LedgerSettlement.ledger_id == ledger.id, LedgerSettlement.state == "CONFIRMED").order_by(LedgerSettlement.paid_on, LedgerSettlement.created_at)):
        effect = {str(s.from_participant_id): s.amount_paisa, str(s.to_participant_id): -s.amount_paisa}
        for key, value in effect.items():
            totals[key] += value
        text = f"{state.names.get(s.from_participant_id)} -> {state.names.get(s.to_participant_id)}"
        writer.writerow(["settlement", s.paid_on.isoformat(), _cell(text), s.method_label or "", engine.paisa_text(s.amount_paisa), "", *[engine.paisa_text(effect.get(c, 0)) for c in columns]])
    for column in columns:
        if totals.get(column, 0) != state.net.get(column, 0):
            raise engine.LedgerInvariantError("export does not reconcile with the balances")
    writer.writerow(["balance", "", "", "", "", "", *[engine.paisa_text(totals.get(c, 0)) for c in columns]])
    return out.getvalue()


def charts(session: Session, actor: Actor) -> dict[str, Any]:
    ledger = actor.ledger
    live = (LedgerExpense.ledger_id == ledger.id) & LedgerExpense.deleted_at.is_(None)
    by_category = {c: int(t) for c, t in session.execute(select(LedgerExpense.category, func.sum(LedgerExpense.amount_paisa)).where(live).group_by(LedgerExpense.category)).tuples()}
    by_day = [{"day": d.isoformat(), "amount_paisa": int(t)} for d, t in session.execute(select(LedgerExpense.incurred_on, func.sum(LedgerExpense.amount_paisa)).where(live).group_by(LedgerExpense.incurred_on).order_by(LedgerExpense.incurred_on)).tuples()]
    groups: dict[str, int] = dict.fromkeys((g[0] for g in GROUPS), 0)
    for category, amount in by_category.items():
        groups[GROUP_OF.get(category, "other")] += amount
    return {
        "by_category": [{"category": c, "label": category_label(c), "amount_paisa": a} for c, a in sorted(by_category.items(), key=lambda kv: -kv[1])],
        "by_group": [{"group": key, "label": {"bn": bn, "en": en}, "amount_paisa": groups[key]} for key, bn, en, _ in GROUPS],
        "by_day": by_day,
        "total_paisa": sum(by_category.values()),
    }


def _whole_bdt(paisa: int) -> int:
    return int((Decimal(paisa) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _clear_offer(ledger: Ledger, participants: list[LedgerParticipant]) -> None:
    """Nothing chosen for the offer stays after it ends."""
    ledger.feedback_offered_at, ledger.feedback_destination_id, ledger.feedback_place_ids = None, None, []
    for p in participants:
        p.feedback_consent_at = None


def _trip_over(session: Session, ledger: Ledger) -> bool:
    lifecycle = tour_link.lifecycles(session, [ledger.tour_id]).get(ledger.tour_id) if ledger.tour_id else None
    return ledger.state == "CLOSED" or lifecycle == "COMPLETED"


def trip_destinations(session: Session, ledger: Ledger) -> set[uuid.UUID]:
    """Where the trip went, as far as the ledger knows: its Trip Brief's destination, else its tour's."""
    snapshot = ledger.plan_snapshot or {}
    if isinstance(snapshot.get("destination"), dict):
        try:
            return {uuid.UUID(str(snapshot["destination"].get("id")))}
        except ValueError:
            pass
    return tour_link.destination_ids(session, ledger.tour_id) if ledger.tour_id is not None else set()


def _keep_choices(session: Session, ledger: Ledger, body: Any) -> None:
    """Places visited and, when the ledger does not know it, the destination; both optional (#267)."""
    known = trip_destinations(session, ledger)
    if body.destination_id is not None:
        if known and body.destination_id not in known:
            raise invalid("destination_id", "NOT_IN_TRIP")
        candidates.published_destination(session, body.destination_id)
        ledger.feedback_destination_id = body.destination_id
    allowed = known or ({ledger.feedback_destination_id} if ledger.feedback_destination_id else set())
    places = candidates.check_places(session, body.place_ids, allowed)
    ledger.feedback_place_ids = sorted({*ledger.feedback_place_ids, *places})[: candidates.MAX_PLACES]


def feedback(session: Session, actor: Actor, body: Any) -> dict[str, Any]:
    """16.6 and #267: offered by an organiser once the ledger is closed; a staff candidate only when everyone
    agrees. One "no" ends it for good, and so does sharing."""
    ledger = actor.ledger
    if ledger.feedback_outcome is not None or not _trip_over(session, ledger):
        raise ApiError("INVALID_TRANSITION")
    participants = list(session.scalars(select(LedgerParticipant).where(LedgerParticipant.ledger_id == ledger.id).with_for_update()))
    if body.action == "DECLINE":
        if ledger.feedback_offered_at is None:
            policy.require(actor.role, "ledger.close")  # before an offer only an organiser answers for the group
        elif actor.me.kind != "MEMBER":
            raise ApiError("INVALID_TRANSITION")
        _clear_offer(ledger, participants)
        ledger.feedback_outcome = "DECLINED"
        feed.bump(session, ledger, "feedback.declined", actor=actor.me.id)
    else:
        if ledger.state != "CLOSED" or actor.me.kind != "MEMBER":
            raise ApiError("INVALID_TRANSITION")  # the totals must not change after people agree to them
        if body.action == "OFFER":
            policy.require(actor.role, "ledger.close")
            if ledger.feedback_offered_at is not None or _blocked(session, ledger, participants):
                raise ApiError("INVALID_TRANSITION")
            _clear_offer(ledger, participants)
            ledger.feedback_offered_at = utcnow()
            feed.bump(session, ledger, "feedback.offered", actor=actor.me.id)
        elif ledger.feedback_offered_at is None:
            raise ApiError("INVALID_TRANSITION")
        _keep_choices(session, ledger, body)
        actor.me.feedback_consent_at = utcnow()  # whoever asks the group agrees too
        feed.bump(session, ledger, "feedback.agreed", actor=actor.me.id)
        members = [p for p in participants if p.kind == "MEMBER" and p.user_id is not None]
        if members and all(p.feedback_consent_at is not None for p in members):
            _make_candidate(session, actor)
            _clear_offer(ledger, participants)
            ledger.feedback_outcome = "SHARED"
    session.flush()
    return {"feedback": feedback_state(session, actor)} | {"summary": summary(session, actor)}


def _blocked(session: Session, ledger: Ledger, participants: list[LedgerParticipant]) -> str | None:
    """Why the totals cannot be offered: a placeholder cannot consent, and an empty ledger has nothing to share."""
    if any(p.kind == "PLACEHOLDER" and p.left_at is None for p in participants):
        return "PLACEHOLDERS"
    spent = session.scalar(select(func.count()).select_from(LedgerExpense).where(LedgerExpense.ledger_id == ledger.id, LedgerExpense.deleted_at.is_(None)))
    return None if spent else "NO_EXPENSES"


def feedback_state(session: Session, actor: Actor) -> dict[str, Any]:
    ledger = actor.ledger
    participants = list(session.scalars(select(LedgerParticipant).where(LedgerParticipant.ledger_id == ledger.id)))
    members = [p for p in participants if p.kind == "MEMBER" and p.user_id is not None]
    known = trip_destinations(session, ledger) or ({ledger.feedback_destination_id} if ledger.feedback_destination_id else set())
    destinations = session.scalars(select(Destination).where(Destination.id.in_(known), Destination.status == DestinationStatus.PUBLISHED).order_by(Destination.name_en))
    return {
        "pending": ledger.feedback_outcome is None and _trip_over(session, ledger),
        "outcome": ledger.feedback_outcome,
        "offered": ledger.feedback_offered_at is not None,
        "agreed": sum(1 for p in members if p.feedback_consent_at is not None),
        "needed": len(members),
        "you_agreed": actor.me.feedback_consent_at is not None,
        "blocked": _blocked(session, ledger, participants),
        "destinations": [{"id": str(d.id), "name_bn": d.name_bn, "name_en": d.name_en} for d in destinations],
        "place_ids": ledger.feedback_place_ids,
    }


def _planned_versus_actual(session: Session, actor: Actor) -> dict[str, Any] | None:
    """The figures of the budget screen (12.10), without anyone's own share."""
    compared = comparison(session, actor)
    if compared["plan"] is None:
        return None
    normal = compared["normalised"]["group_total"]
    return {
        "source": compared["plan"]["source"], "low": normal["low"], "expected": compared["plan"].get("expected"), "high": normal["high"],
        "actual": compared["actual"]["group_total"], "by_category": compared["by_category"], "warnings": compared["warnings"],
    }


def _make_candidate(session: Session, actor: Actor) -> None:
    ledger = actor.ledger
    known = trip_destinations(session, ledger) or ({ledger.feedback_destination_id} if ledger.feedback_destination_id else set())
    # A tour through several places has no single destination; the one the group named is used when it did.
    chosen = ledger.feedback_destination_id or (next(iter(known)) if len(known) == 1 else None)
    destination = session.get(Destination, chosen) if chosen else None
    live = (LedgerExpense.ledger_id == ledger.id) & LedgerExpense.deleted_at.is_(None)
    detail: dict[str, int] = {}
    groups: dict[str, int] = defaultdict(int)
    for category, amount in session.execute(select(LedgerExpense.category, func.sum(LedgerExpense.amount_paisa)).where(live).group_by(LedgerExpense.category)).tuples():
        detail[category] = _whole_bdt(int(amount))
        groups[GROUP_OF.get(category, "other")] += int(amount)
    state = load_state(session, ledger)
    party = len([p for p in state.participants if state.position(p.id).share > 0 or str(p.id) in state.guardian_of]) or 1
    days = (ledger.end_date - ledger.start_date).days + 1 if ledger.start_date and ledger.end_date else None
    session.add(LedgerFeedbackCandidate(
        origin="LEDGER", destination_id=destination.id if destination else None, start_date=ledger.start_date, days=days if days and days <= candidates.MAX_DAYS else None,
        party_size=min(party, 30), category_totals_bdt={k: _whole_bdt(v) for k, v in groups.items()}, category_detail_bdt=detail,
        visited_place_ids=ledger.feedback_place_ids, plan_comparison=_planned_versus_actual(session, actor),
    ))
    feed.bump(session, ledger, "feedback.shared", actor=actor.me.id)


def link_tour(session: Session, actor: Actor, body: Any) -> dict[str, Any]:
    ledger = actor.ledger
    if actor.role != policy.OWNER or ledger.kind != "STANDALONE":
        raise ApiError("FORBIDDEN")
    _check_version(ledger.version, body.expected_version)
    if ledger.state != "OPEN":
        raise ApiError("LEDGER_CLOSED")
    tour_link.link_standalone(session, ledger, actor.user_id, body.tour_public_id.strip().upper())
    session.flush()
    return summary(session, actor)


__all__ = ["charts", "csv_export", "feedback", "feedback_state", "link_tour"]
