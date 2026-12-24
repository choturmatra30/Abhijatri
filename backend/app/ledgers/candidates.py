"""Real trip costs offered to staff (#267; Features/Cost-Splitter-System-Design.md 16.6).

A candidate is an anonymous summary: destination, dates, party size, whole-BDT totals and, when chosen, places
visited. It comes from a ledger whose every member agreed, or from the quick cost form of a member without a
ledger. Nothing here changes a price: staff may turn one into a **draft** ``community_report`` record, which then
goes through the normal publishing step, or dismiss it with a reason. A candidate sealed for the accuracy check
(Cost-Planner 14) can never become a price.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import crypto
from app.admin import audit
from app.auth.sessions import Principal
from app.errors import ApiError
from app.ledgers.models import (
    CATEGORIES,
    Ledger,
    LedgerExpense,
    LedgerFeedbackCandidate,
    LedgerParticipant,
    utcnow,
)
from app.ledgers.plan import GROUP_OF, GROUPS
from app.ledgers.service import _cursor, _uncursor, category_label, invalid
from app.models import Destination, DestinationStatus
from app.places.models import DestinationPlace
from app.planner import admin as planner_admin
from app.planner import catalogue as C
from app.planner import engine as E
from app.planner import rules as R
from app.planner import schemas as PS
from app.planner import service as planner
from app.planner.models import PlannerItem, PlannerPriceRecord
from app.planner.suggestions import _cheapest
from app.planner.texts import TRAVELLER_REPORT_LICENCE

OUTLIER_TIMES = 3  # R5: more than three times the current expected price per person per day
MAX_DAYS = 60
MAX_AGE = timedelta(days=366)
MAX_PLACES = 30
_TRIP_LABEL = "abhijatri:trip-costs:v1"
Taka = Annotated[int, Field(strict=True, ge=0, le=10_000_000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuickFormIn(Strict):
    """A member's own trip that never used the Cost Splitter: one total per category, no free text."""

    destination_id: uuid.UUID
    start_date: date
    end_date: date
    party_size: int = Field(strict=True, ge=1, le=30)
    totals: dict[Literal["intercity_transport", "accommodation", "food", "local_transport", "entry_fee", "guide_permit", "activity", "other"], Taka]
    place_ids: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_PLACES)


class UseIn(Strict):
    """The draft price staff write from a candidate. The source fields are filled by the server."""

    item_id: uuid.UUID
    tier: R.Tier
    unit: R.PricingUnit
    capacity: int | None = Field(default=None, ge=1, le=500)
    basis: E.Basis | None = None
    low: int = Field(ge=0, le=10_000_000)
    expected: int = Field(ge=0, le=10_000_000)
    high: int = Field(ge=0, le=10_000_000)
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _some_price(self) -> UseIn:
        if self.high <= 0:
            raise ValueError("the price must be above zero")
        return self


class DecisionIn(Strict):
    reason: str = Field(min_length=3, max_length=500)


# ---------------------------------------------------------------- places visited


def published_destination(session: Session, destination_id: uuid.UUID | None, field: str = "destination_id") -> Destination:
    row = session.get(Destination, destination_id) if destination_id else None
    if row is None or row.status is not DestinationStatus.PUBLISHED:
        raise invalid(field, "NOT_FOUND")
    return row


def check_places(session: Session, place_ids: list[uuid.UUID], destination_ids: set[uuid.UUID]) -> list[str]:
    """The chosen places as text ids, in one order; all published and inside one of the trip's destinations."""
    wanted = set(place_ids)
    if not wanted:
        return []
    found = set(session.scalars(select(DestinationPlace.id).where(DestinationPlace.id.in_(wanted), DestinationPlace.destination_id.in_(destination_ids), DestinationPlace.is_published.is_(True))))
    if found != wanted:
        raise invalid("place_ids", "NOT_FOUND")
    return sorted(str(i) for i in wanted)


# ---------------------------------------------------------------- the quick cost form


def trip_keys(user_id: uuid.UUID, start: date, end: date) -> list[bytes]:
    """One key per member and trip dates, under every retained secret; the current one first. It cannot be turned
    back into the member, and the member's id is stored nowhere on the candidate."""
    return [value for _, value in crypto.candidate_digests(_TRIP_LABEL, f"{user_id}|{start.isoformat()}|{end.isoformat()}")]


def _has_ledger(session: Session, user_id: uuid.UUID, start: date, end: date) -> bool:
    """Did this member's group record expenses for these dates? Then the ledger is the source, and everyone in it
    must agree (R1): the form is not a way around one person's "no"."""
    return session.scalar(
        select(Ledger.id)
        .join(LedgerParticipant, LedgerParticipant.ledger_id == Ledger.id)
        .where(LedgerParticipant.user_id == user_id, Ledger.start_date == start, Ledger.end_date == end)
        .where(select(LedgerExpense.id).where(LedgerExpense.ledger_id == Ledger.id, LedgerExpense.deleted_at.is_(None)).exists())
        .limit(1)
    ) is not None


def submit_quick_form(session: Session, user_id: uuid.UUID, body: QuickFormIn) -> None:
    today = planner.today()
    if body.end_date < body.start_date:
        raise invalid("end_date", "BEFORE_START")
    if body.end_date > today:
        raise invalid("end_date", "IN_FUTURE")
    if body.start_date < today - MAX_AGE:
        raise invalid("start_date", "TOO_OLD")
    days = (body.end_date - body.start_date).days + 1
    if days > MAX_DAYS:
        raise invalid("end_date", "OUT_OF_RANGE")
    totals = {category: body.totals[category] for category in CATEGORIES if body.totals.get(category)}  # type: ignore[index, call-overload]
    if not totals:
        raise invalid("totals", "REQUIRED")
    published_destination(session, body.destination_id)
    places = check_places(session, body.place_ids, {body.destination_id})
    if _has_ledger(session, user_id, body.start_date, body.end_date):
        raise ApiError("TRIP_HAS_LEDGER")
    keys = trip_keys(user_id, body.start_date, body.end_date)
    if session.scalar(select(LedgerFeedbackCandidate.id).where(LedgerFeedbackCandidate.trip_key.in_(keys))) is not None:
        raise ApiError("TRIP_ALREADY_SHARED")
    groups: dict[str, int] = {}
    for category, amount in totals.items():
        groups[GROUP_OF[category]] = groups.get(GROUP_OF[category], 0) + amount
    try:
        with session.begin_nested():
            session.add(LedgerFeedbackCandidate(
                origin="QUICK_FORM", trip_key=keys[0], destination_id=body.destination_id, start_date=body.start_date, days=days,
                party_size=body.party_size, category_totals_bdt=groups, category_detail_bdt=totals, visited_place_ids=places,
            ))
            session.flush()
    except IntegrityError as error:  # two sends at the same moment: the unique key lets one through
        raise ApiError("TRIP_ALREADY_SHARED") from error


# ---------------------------------------------------------------- staff


class Expected:
    """Today's expected cost per person per day: standard tier, lowest-priced option of each choice group."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.catalogues: dict[uuid.UUID, C.Catalogue] = {}
        self.known: dict[tuple[uuid.UUID, int, int], tuple[int, bool] | None] = {}

    def of(self, destination_id: uuid.UUID | None, days: int | None, party: int) -> tuple[int, bool] | None:
        if destination_id is None or days is None:
            return None
        key = (destination_id, days, party)
        if key not in self.known:
            self.known[key] = self._price(*key)
        return self.known[key]

    def _price(self, destination_id: uuid.UUID, days: int, party: int) -> tuple[int, bool] | None:
        try:
            if destination_id not in self.catalogues:
                self.catalogues[destination_id] = planner.load_catalogue(self.session, destination_id)
            catalogue = self.catalogues[destination_id]
            as_of = planner.today()
            dates: dict[str, Any] = {"start_date": as_of, "days": days, "party": party, "tier": R.Tier.STANDARD}
            trip = planner.engine_trip(PS.TripDates(**dates))
            chosen, missing = _cheapest(catalogue, trip, R.Tier.STANDARD, as_of, max(days - 1, 0))
            if not chosen:
                return None
            choices = PS.ChoicesIn(**{group: item.key for group, item in chosen.items()})
            estimate = planner.price(catalogue, PS.EstimateRequest(destination_id=destination_id, choices=choices, **dates), as_of)
        except (ApiError, ValueError):  # not priced, or outside the planner's limits (longer or larger than it prices)
            return None
        return _round(Decimal(str(estimate.total.expected)) / (party * days)), not missing and not estimate.no_data


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _view(row: LedgerFeedbackCandidate, destinations: dict[uuid.UUID, Destination], places: dict[str, DestinationPlace], expected: Expected) -> dict[str, Any]:
    destination = destinations.get(row.destination_id) if row.destination_id else None
    total = sum(int(v) for v in row.category_totals_bdt.values())
    person_day = _round(Decimal(total) / (row.party_size * row.days)) if row.days else None
    current = expected.of(row.destination_id, row.days, row.party_size)
    end = row.start_date + timedelta(days=row.days - 1) if row.start_date and row.days else None
    detail = row.category_detail_bdt or {}
    return {
        "id": str(row.id),
        "origin": row.origin,
        "status": row.status,
        "sealed": row.sealed,
        "destination": {"id": str(destination.id), "name_bn": destination.name_bn, "name_en": destination.name_en} if destination else None,
        "start_date": row.start_date.isoformat() if row.start_date else None,
        "end_date": end.isoformat() if end else None,
        "days": row.days,
        "party_size": row.party_size,
        "total_bdt": total,
        "per_person_day_bdt": person_day,
        "expected_per_person_day_bdt": current[0] if current else None,
        "expected_complete": current[1] if current else None,
        "outlier": bool(current and person_day is not None and person_day > OUTLIER_TIMES * current[0]) if current else None,
        "groups": [{"group": key, "label": {"bn": bn, "en": en}, "total_bdt": int(row.category_totals_bdt.get(key, 0))} for key, bn, en, _ in GROUPS],
        "categories": [{"category": c, "label": category_label(c), "total_bdt": int(v)} for c, v in detail.items()],
        "places": [{"id": i, "name_bn": places[i].name_bn, "name_en": places[i].name_en} for i in row.visited_place_ids if i in places],
        "plan": row.plan_comparison,
        "price_record_ids": row.price_record_ids,
        "decision_reason": row.decision_reason,
        "decided_at": row.decided_at.isoformat() if row.decided_at else None,
        "created_at": row.created_at.isoformat(),
    }


def _present(session: Session, rows: list[LedgerFeedbackCandidate]) -> list[dict[str, Any]]:
    destinations = {d.id: d for d in session.scalars(select(Destination).where(Destination.id.in_({r.destination_id for r in rows if r.destination_id})))}
    wanted = {uuid.UUID(i) for r in rows for i in r.visited_place_ids}
    places = {str(p.id): p for p in session.scalars(select(DestinationPlace).where(DestinationPlace.id.in_(wanted)))} if wanted else {}
    expected = Expected(session)
    return [_view(r, destinations, places, expected) for r in rows]


def staff_list(session: Session, *, status: str, origin: str | None, destination_id: uuid.UUID | None, after: str | None, limit: int) -> dict[str, Any]:
    T = LedgerFeedbackCandidate
    query = select(T).where(T.status == status).order_by(T.created_at.desc(), T.id.desc())
    if origin:
        query = query.where(T.origin == origin)
    if destination_id:
        query = query.where(T.destination_id == destination_id)
    cursor = _uncursor(after)
    if cursor:
        moment: datetime = cursor[0]
        query = query.where(or_(T.created_at < moment, and_(T.created_at == moment, T.id < cursor[1])))
    rows = list(session.scalars(query.limit(limit + 1)))
    page = rows[:limit]
    return {"items": _present(session, page), "next_cursor": _cursor(page[-1].created_at, page[-1].id) if len(rows) > limit else None}


def _locked(session: Session, candidate_id: uuid.UUID) -> LedgerFeedbackCandidate:
    row = session.get(LedgerFeedbackCandidate, candidate_id, with_for_update=True)
    if row is None:
        raise ApiError("NOT_FOUND")
    return row


def _decided(session: Session, principal: Principal, row: LedgerFeedbackCandidate, action: str, request_id: str, *, reason: str | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    row.decided_by, row.decided_at = principal.user.id, utcnow()
    session.flush()
    audit.record(session, actor=principal, action=action, target_type="cost_candidate", target_id=row.id, reason=reason, metadata={"origin": row.origin, **(metadata or {})}, request_id=request_id)
    return _present(session, [row])[0]


def use(session: Session, principal: Principal, candidate_id: uuid.UUID, body: UseIn, request_id: str) -> dict[str, Any]:
    """A draft community price for one item. One report can hold several prices (food, stay ...), so it may be used
    again for another item; never twice for the same item and tier."""
    row = _locked(session, candidate_id)
    if row.sealed or row.status == "DISMISSED":
        raise ApiError("INVALID_TRANSITION")
    item = session.get(PlannerItem, body.item_id)
    if item is None or row.destination_id is None or item.destination_id != row.destination_id:
        raise invalid("item_id", "NOT_FOUND")
    if not row.category_totals_bdt.get(GROUP_OF.get(item.category, "other")):
        raise invalid("item_id", "NOT_IN_REPORT")  # nothing was spent on this kind of thing
    earlier = [uuid.UUID(i) for i in row.price_record_ids]
    if earlier and session.scalar(select(PlannerPriceRecord.id).where(PlannerPriceRecord.id.in_(earlier), PlannerPriceRecord.item_id == item.id, PlannerPriceRecord.tier == body.tier.value)):
        raise invalid("item_id", "DUPLICATE")
    end = row.start_date + timedelta(days=row.days - 1) if row.start_date and row.days else row.created_at.date()
    kind = "quick cost form" if row.origin == "QUICK_FORM" else "Cost Splitter ledger"
    record = planner_admin.create_record(session, principal, planner_admin.RecordCreate(
        item_id=item.id, tier=body.tier, unit=body.unit, capacity=body.capacity, basis=body.basis, low=body.low, expected=body.expected, high=body.high,
        source_type="community_report",
        source_ref=f"Anonymous trip report {row.id} ({kind}): {row.party_size} people, {row.days or '?'} days, from {row.start_date or 'unknown date'}",
        publisher="Abhijatri travellers (community report, not independently verified)", verified_on=min(end, planner.today()), reports=1, language="en",
        licence=TRAVELLER_REPORT_LICENCE, researcher=(principal.user.display_name or "Abhijatri staff")[:120], notes=body.note, status="draft",
    ), request_id)
    row.status = "USED"
    row.price_record_ids = [*row.price_record_ids, str(record.id)]
    return {"candidate": _decided(session, principal, row, "cost_candidate.used", request_id, metadata={"record_id": str(record.id), "item_key": item.item_key}), "record": record.model_dump(mode="json")}


def dismiss(session: Session, principal: Principal, candidate_id: uuid.UUID, body: DecisionIn, request_id: str) -> dict[str, Any]:
    row = _locked(session, candidate_id)
    if row.status != "NEW":
        raise ApiError("INVALID_TRANSITION")
    row.status, row.decision_reason = "DISMISSED", body.reason.strip()
    return _decided(session, principal, row, "cost_candidate.dismissed", request_id, reason=body.reason.strip())


def seal(session: Session, principal: Principal, candidate_id: uuid.UUID, body: DecisionIn, request_id: str) -> dict[str, Any]:
    """R4: kept for the accuracy check. There is no way back, or a price could leak into its own test."""
    row = _locked(session, candidate_id)
    if row.sealed or row.status != "NEW":
        raise ApiError("INVALID_TRANSITION")
    row.sealed, row.decision_reason = True, body.reason.strip()
    return _decided(session, principal, row, "cost_candidate.sealed", request_id, reason=body.reason.strip())
