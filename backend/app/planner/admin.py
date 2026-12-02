"""Staff maintenance of the planner catalogue and destination advisories (Gantt E10).

Every change is one audited unit of work (actor, time, before/after values; Cost-Planner.md 15). Records
are never hard-deleted: retiring keeps the row so saved briefs and audit history still resolve it.
Validation mirrors Features/Cost-Planner.md section 4; the database CHECKs are the backstop.
Demo data (``is_demo``) is created only by the seed loader, never through these endpoints.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin import audit
from app.auth.sessions import Principal
from app.errors import ApiError
from app.models import AdvisorySeverity, Destination, DestinationAdvisory, SourceType, utcnow
from app.planner import catalogue as C
from app.planner import engine as E
from app.planner import rules as R
from app.planner.models import PlannerItem, PlannerPriceRecord, PlannerSeasonDate
from app.planner.schemas import KEY_PATTERN, PlannerSourceType
from app.planner.service import today

Selection = Literal["required", "choice", "optional"]
ChoiceGroup = Literal["intercity_transport", "accommodation", "local_transport"]
Status = Literal["draft", "published"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- schemas ---------------------------------------------------------------------------------------------------


class ItemCreate(Strict):
    destination_id: uuid.UUID
    item_key: str = Field(min_length=2, max_length=64, pattern=KEY_PATTERN)
    category: R.Category
    selection: Selection
    choice_group: ChoiceGroup | None = None
    name_bn: str = Field(min_length=1, max_length=160)
    name_en: str = Field(min_length=1, max_length=160)
    description_bn: str | None = Field(default=None, max_length=2000)
    description_en: str | None = Field(default=None, max_length=2000)
    sort_order: int = Field(default=0, ge=0, le=10_000)

    @model_validator(mode="after")
    def _group_iff_choice(self) -> ItemCreate:
        if (self.selection == "choice") != (self.choice_group is not None):
            raise ValueError("choice_group is required exactly when selection is 'choice'")
        return self


class ItemUpdate(Strict):
    name_bn: str | None = Field(default=None, min_length=1, max_length=160)
    name_en: str | None = Field(default=None, min_length=1, max_length=160)
    description_bn: str | None = Field(default=None, max_length=2000)
    description_en: str | None = Field(default=None, max_length=2000)
    sort_order: int | None = Field(default=None, ge=0, le=10_000)
    is_active: bool | None = None


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    destination_id: uuid.UUID
    item_key: str
    category: str
    selection: str
    choice_group: str | None
    name_bn: str
    name_en: str
    description_bn: str | None
    description_en: str | None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class _RecordFields(Strict):
    tier: R.Tier
    unit: R.PricingUnit
    capacity: int | None = Field(default=None, ge=1, le=500)
    basis: E.Basis | None = None
    low: int = Field(ge=0, le=10_000_000)
    expected: int = Field(ge=0, le=10_000_000)
    high: int = Field(ge=0, le=10_000_000)
    source_type: PlannerSourceType
    source_ref: str = Field(min_length=3, max_length=2000)
    source_url: HttpUrl | None = None
    publisher: str = Field(min_length=1, max_length=160)
    verified_on: date
    valid_until: date | None = None
    reports: int = Field(default=0, ge=0, le=10_000)
    language: Literal["bn", "en"] = "en"
    licence: str = Field(min_length=1, max_length=160)
    researcher: str = Field(min_length=1, max_length=120)
    reviewer: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class RecordCreate(_RecordFields):
    item_id: uuid.UUID
    status: Status = "draft"


class RecordUpdate(Strict):
    """Partial update. The item and the demo flag never change; send the version in ``If-Match``."""

    tier: R.Tier | None = None
    unit: R.PricingUnit | None = None
    capacity: int | None = Field(default=None, ge=1, le=500)
    basis: E.Basis | None = None
    low: int | None = Field(default=None, ge=0, le=10_000_000)
    expected: int | None = Field(default=None, ge=0, le=10_000_000)
    high: int | None = Field(default=None, ge=0, le=10_000_000)
    source_type: PlannerSourceType | None = None
    source_ref: str | None = Field(default=None, min_length=3, max_length=2000)
    source_url: HttpUrl | None = None
    publisher: str | None = Field(default=None, min_length=1, max_length=160)
    verified_on: date | None = None
    valid_until: date | None = None
    reports: int | None = Field(default=None, ge=0, le=10_000)
    language: Literal["bn", "en"] | None = None
    licence: str | None = Field(default=None, min_length=1, max_length=160)
    researcher: str | None = Field(default=None, min_length=1, max_length=120)
    reviewer: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)
    reason: str | None = Field(default=None, max_length=500)


class VerifyBody(Strict):
    """Re-check a price at its source: refreshes ``verified_on`` (default today) and optionally the amounts."""

    source_ref: str = Field(min_length=3, max_length=2000)
    source_url: HttpUrl | None = None
    verified_on: date | None = None
    low: int | None = Field(default=None, ge=0, le=10_000_000)
    expected: int | None = Field(default=None, ge=0, le=10_000_000)
    high: int | None = Field(default=None, ge=0, le=10_000_000)
    valid_until: date | None = None
    reports: int | None = Field(default=None, ge=0, le=10_000)


class ReasonBody(Strict):
    reason: str = Field(min_length=3, max_length=500)


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_id: uuid.UUID
    tier: str
    unit: str
    capacity: int | None
    basis: str | None
    low: int
    expected: int
    high: int
    source_type: str
    source_ref: str
    source_url: str | None
    publisher: str
    verified_on: date
    valid_until: date | None
    reports: int
    language: str
    licence: str
    researcher: str
    reviewer: str | None
    notes: str | None
    status: str
    is_demo: bool
    version: int
    freshness: str = "fresh"
    created_at: datetime
    updated_at: datetime


class SeasonCreate(Strict):
    destination_id: uuid.UUID | None = None
    day: date
    band: Literal["peak", "public_holiday"]
    label_bn: str = Field(min_length=1, max_length=160)
    label_en: str = Field(min_length=1, max_length=160)
    source_ref: str = Field(min_length=3, max_length=2000)


class SeasonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    destination_id: uuid.UUID | None
    day: date
    band: str
    label_bn: str
    label_en: str
    source_ref: str
    is_demo: bool
    created_at: datetime


class AdvisoryCreate(Strict):
    destination_id: uuid.UUID
    severity: AdvisorySeverity
    title_bn: str = Field(min_length=1, max_length=160)
    title_en: str = Field(min_length=1, max_length=160)
    text_bn: str = Field(min_length=1, max_length=4000)
    text_en: str = Field(min_length=1, max_length=4000)
    effective_on: date
    valid_until: date
    source_type: SourceType
    source_ref: str = Field(min_length=3, max_length=2000)
    publisher: str = Field(min_length=1, max_length=160)
    verified_on: date
    next_review_on: date | None = None
    licence: str = Field(min_length=1, max_length=160)
    researcher: str = Field(min_length=1, max_length=120)
    reviewer: str | None = Field(default=None, max_length=120)
    is_published: bool = False

    @model_validator(mode="after")
    def _window(self) -> AdvisoryCreate:
        if self.valid_until < self.effective_on:
            raise ValueError("valid_until must not be before effective_on")
        return self


class AdvisoryUpdate(Strict):
    severity: AdvisorySeverity | None = None
    title_bn: str | None = Field(default=None, min_length=1, max_length=160)
    title_en: str | None = Field(default=None, min_length=1, max_length=160)
    text_bn: str | None = Field(default=None, min_length=1, max_length=4000)
    text_en: str | None = Field(default=None, min_length=1, max_length=4000)
    effective_on: date | None = None
    valid_until: date | None = None
    next_review_on: date | None = None
    reviewer: str | None = Field(default=None, max_length=120)
    is_published: bool | None = None
    reason: str | None = Field(default=None, max_length=500)


class AdvisoryVerify(Strict):
    source_ref: str = Field(min_length=3, max_length=2000)
    verified_on: date | None = None
    next_review_on: date | None = None
    valid_until: date | None = None


class AdvisoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    destination_id: uuid.UUID
    severity: AdvisorySeverity
    title_bn: str
    title_en: str
    text_bn: str
    text_en: str
    effective_on: date
    valid_until: date
    source_type: SourceType
    source_ref: str
    publisher: str
    verified_on: date
    next_review_on: date | None
    licence: str
    researcher: str
    reviewer: str | None
    is_published: bool
    updated_at: datetime


# ---- helpers ---------------------------------------------------------------------------------------------------


def _invalid(field: str, code: str = "INVALID_VALUE") -> ApiError:
    return ApiError("VALIDATION_FAILED", field_errors=[{"field": field, "code": code}])


def _not_future(day: date, field: str) -> None:
    if day > today():
        raise _invalid(field, "IN_FUTURE")


def _check_version(current: int, expected: int | None) -> None:
    if expected is not None and expected != current:
        raise ApiError("EDIT_CONFLICT")


def _snapshot(row: Any, fields: list[str]) -> dict[str, Any]:
    out = {}
    for name in fields:
        value = getattr(row, name)
        out[name] = value.isoformat() if isinstance(value, date) else (value.value if hasattr(value, "value") else value)
    return out


def _record(session: Session, principal: Principal, action: str, target_type: str, target_id: Any, request_id: str,
            *, reason: str | None = None, metadata: dict[str, Any] | None = None) -> None:
    audit.record(session, actor=principal, action=action, target_type=target_type, target_id=target_id,
                 reason=reason, metadata=metadata, request_id=request_id)


def _destination(session: Session, destination_id: uuid.UUID) -> Destination:
    destination = session.get(Destination, destination_id)
    if destination is None:
        raise _invalid("destination_id", "NOT_FOUND")
    return destination


def check_record_contract(values: dict[str, Any], field_prefix: str = "") -> None:
    """Section 4, with field errors a form can show (the engine and the DB enforce the same rules)."""
    unit = R.PricingUnit(values["unit"])
    errors = []
    if not values["low"] <= values["expected"] <= values["high"]:
        errors.append({"field": f"{field_prefix}expected", "code": "AMOUNT_ORDER"})
    if (unit in R.CAPACITY_UNITS) != (values.get("capacity") is not None):
        errors.append({"field": f"{field_prefix}capacity", "code": "REQUIRED" if unit in R.CAPACITY_UNITS else "NOT_ALLOWED"})
    if (unit in E.BASIS_UNITS) != (values.get("basis") is not None):
        errors.append({"field": f"{field_prefix}basis", "code": "REQUIRED" if unit in E.BASIS_UNITS else "NOT_ALLOWED"})
    until = values.get("valid_until")
    if until is not None and until < values["verified_on"]:
        errors.append({"field": f"{field_prefix}valid_until", "code": "BEFORE_VERIFIED_ON"})
    if values["verified_on"] > today():
        errors.append({"field": f"{field_prefix}verified_on", "code": "IN_FUTURE"})
    if errors:
        raise ApiError("VALIDATION_FAILED", field_errors=errors)


RECORD_FIELDS = ["tier", "unit", "capacity", "basis", "low", "expected", "high", "source_type", "source_ref", "source_url",
                 "publisher", "verified_on", "valid_until", "reports", "language", "licence", "researcher", "reviewer",
                 "notes", "status"]


def record_out(row: PlannerPriceRecord) -> RecordOut:
    out = RecordOut.model_validate(row)
    out.freshness = C.freshness_of(row, today())
    return out


# ---- items -----------------------------------------------------------------------------------------------------


def list_items(session: Session, destination_id: uuid.UUID | None) -> list[ItemOut]:
    query = select(PlannerItem)
    if destination_id is not None:
        query = query.where(PlannerItem.destination_id == destination_id)
    rows = session.scalars(query.order_by(PlannerItem.destination_id, PlannerItem.sort_order, PlannerItem.item_key))
    return [ItemOut.model_validate(r) for r in rows]


def create_item(session: Session, principal: Principal, body: ItemCreate, request_id: str) -> ItemOut:
    _destination(session, body.destination_id)
    exists = session.scalar(
        select(PlannerItem.id).where(PlannerItem.destination_id == body.destination_id, PlannerItem.item_key == body.item_key)
    )
    if exists is not None:
        raise _invalid("item_key", "DUPLICATE")
    row = PlannerItem(**body.model_dump(mode="json") | {"destination_id": body.destination_id})
    session.add(row)
    session.flush()
    _record(session, principal, "planner_item.created", "planner_item", row.id, request_id,
            metadata={"item_key": row.item_key, "destination_id": str(row.destination_id)})
    return ItemOut.model_validate(row)


def update_item(session: Session, principal: Principal, item_id: uuid.UUID, body: ItemUpdate, request_id: str) -> ItemOut:
    row = session.get(PlannerItem, item_id, with_for_update=True)
    if row is None:
        raise ApiError("NOT_FOUND")
    changed = body.model_dump(exclude_unset=True)
    before = _snapshot(row, list(changed))
    for name, value in changed.items():
        setattr(row, name, value)
    session.flush()
    _record(session, principal, "planner_item.updated", "planner_item", row.id, request_id,
            metadata={"before": before, "after": _snapshot(row, list(changed))})
    return ItemOut.model_validate(row)


# ---- price records ---------------------------------------------------------------------------------------------


def list_records(
    session: Session,
    *,
    destination_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    tier: R.Tier | None = None,
    status: str | None = None,
    freshness: str | None = None,
    is_demo: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[RecordOut]:
    query = select(PlannerPriceRecord).join(PlannerItem, PlannerItem.id == PlannerPriceRecord.item_id)
    if destination_id is not None:
        query = query.where(PlannerItem.destination_id == destination_id)
    if item_id is not None:
        query = query.where(PlannerPriceRecord.item_id == item_id)
    if tier is not None:
        query = query.where(PlannerPriceRecord.tier == tier.value)
    if status is not None:
        query = query.where(PlannerPriceRecord.status == status)
    if is_demo is not None:
        query = query.where(PlannerPriceRecord.is_demo.is_(is_demo))
    rows = session.scalars(query.order_by(PlannerItem.item_key, PlannerPriceRecord.tier, PlannerPriceRecord.id))
    out = [record_out(r) for r in rows]
    if freshness is not None:
        out = [r for r in out if r.freshness == freshness]
    return out[offset : offset + limit]


def _get_record(session: Session, record_id: uuid.UUID) -> PlannerPriceRecord:
    row = session.get(PlannerPriceRecord, record_id, with_for_update=True)
    if row is None:
        raise ApiError("NOT_FOUND")
    return row


def create_record(session: Session, principal: Principal, body: RecordCreate, request_id: str) -> RecordOut:
    if session.get(PlannerItem, body.item_id) is None:
        raise _invalid("item_id", "NOT_FOUND")
    values = body.model_dump(mode="python")
    values["source_url"] = str(body.source_url) if body.source_url else None
    check_record_contract(values)
    row = PlannerPriceRecord(
        **{k: (v.value if hasattr(v, "value") else v) for k, v in values.items()},
        is_demo=False,
        created_by=principal.user.id,
        updated_by=principal.user.id,
    )
    session.add(row)
    session.flush()
    _record(session, principal, "planner_record.created", "planner_record", row.id, request_id,
            metadata={"after": _snapshot(row, RECORD_FIELDS)})
    return record_out(row)


def update_record(session: Session, principal: Principal, record_id: uuid.UUID, body: RecordUpdate,
                  expected: int | None, request_id: str) -> RecordOut:
    row = _get_record(session, record_id)
    _check_version(row.version, expected)
    if row.status == "retired":
        raise ApiError("INVALID_TRANSITION")
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    if "source_url" in changes:
        changes["source_url"] = str(body.source_url) if body.source_url else None
    before = _snapshot(row, RECORD_FIELDS)
    merged = before | {k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()}
    merged["verified_on"] = date.fromisoformat(merged["verified_on"]) if isinstance(merged["verified_on"], str) else merged["verified_on"]
    if isinstance(merged.get("valid_until"), str):
        merged["valid_until"] = date.fromisoformat(merged["valid_until"])
    check_record_contract(merged)
    for name, value in changes.items():
        setattr(row, name, value.value if hasattr(value, "value") else value)
    row.updated_by = principal.user.id
    session.flush()
    _record(session, principal, "planner_record.updated", "planner_record", row.id, request_id, reason=body.reason,
            metadata={"before": before, "after": _snapshot(row, RECORD_FIELDS)})
    return record_out(row)


def publish_record(session: Session, principal: Principal, record_id: uuid.UUID, expected: int | None, request_id: str) -> RecordOut:
    row = _get_record(session, record_id)
    _check_version(row.version, expected)
    if row.status != "draft":
        raise ApiError("INVALID_TRANSITION")
    check_record_contract(_snapshot(row, RECORD_FIELDS) | {"verified_on": row.verified_on, "valid_until": row.valid_until})
    if row.valid_until is not None and row.valid_until < today():
        raise _invalid("valid_until", "EXPIRED")
    row.status = "published"
    row.updated_by = principal.user.id
    session.flush()
    _record(session, principal, "planner_record.published", "planner_record", row.id, request_id)
    return record_out(row)


def retire_record(session: Session, principal: Principal, record_id: uuid.UUID, body: ReasonBody,
                  expected: int | None, request_id: str) -> RecordOut:
    row = _get_record(session, record_id)
    _check_version(row.version, expected)
    if row.status == "retired":
        raise ApiError("INVALID_TRANSITION")
    previous = row.status
    row.status = "retired"
    row.updated_by = principal.user.id
    session.flush()
    _record(session, principal, "planner_record.retired", "planner_record", row.id, request_id, reason=body.reason,
            metadata={"previous_status": previous})
    return record_out(row)


def verify_record(session: Session, principal: Principal, record_id: uuid.UUID, body: VerifyBody,
                  expected: int | None, request_id: str) -> RecordOut:
    row = _get_record(session, record_id)
    _check_version(row.version, expected)
    if row.status == "retired":
        raise ApiError("INVALID_TRANSITION")
    before = _snapshot(row, RECORD_FIELDS)
    updates: dict[str, Any] = {
        "verified_on": body.verified_on or today(),
        "source_ref": body.source_ref,
    }
    if body.source_url is not None:
        updates["source_url"] = str(body.source_url)
    for name in ("low", "expected", "high", "valid_until", "reports"):
        value = getattr(body, name)
        if value is not None:
            updates[name] = value
    merged = {**_snapshot(row, RECORD_FIELDS), **updates}
    merged["valid_until"] = date.fromisoformat(merged["valid_until"]) if isinstance(merged.get("valid_until"), str) else merged.get("valid_until")
    check_record_contract(merged)
    for name, value in updates.items():
        setattr(row, name, value)
    row.updated_by = principal.user.id
    session.flush()
    _record(session, principal, "planner_record.verified", "planner_record", row.id, request_id,
            metadata={"before": before, "after": _snapshot(row, RECORD_FIELDS)})
    return record_out(row)


# ---- season calendar ------------------------------------------------------------------------------------------


def list_season(session: Session, destination_id: uuid.UUID | None, start: date | None, end: date | None) -> list[SeasonOut]:
    query = select(PlannerSeasonDate)
    if destination_id is not None:
        query = query.where((PlannerSeasonDate.destination_id == destination_id) | PlannerSeasonDate.destination_id.is_(None))
    if start is not None:
        query = query.where(PlannerSeasonDate.day >= start)
    if end is not None:
        query = query.where(PlannerSeasonDate.day <= end)
    return [SeasonOut.model_validate(r) for r in session.scalars(query.order_by(PlannerSeasonDate.day, PlannerSeasonDate.band))]


def add_season(session: Session, principal: Principal, body: SeasonCreate, request_id: str) -> SeasonOut:
    if body.destination_id is not None:
        _destination(session, body.destination_id)
    clash = session.scalar(
        select(PlannerSeasonDate.id).where(
            PlannerSeasonDate.day == body.day,
            PlannerSeasonDate.band == body.band,
            PlannerSeasonDate.destination_id.is_(None)
            if body.destination_id is None
            else PlannerSeasonDate.destination_id == body.destination_id,
        )
    )
    if clash is not None:
        raise _invalid("day", "DUPLICATE")
    row = PlannerSeasonDate(**body.model_dump(), created_by=principal.user.id)
    session.add(row)
    session.flush()
    _record(session, principal, "planner_season.added", "planner_season", row.id, request_id,
            metadata={"day": row.day.isoformat(), "band": row.band, "destination_id": str(row.destination_id) if row.destination_id else None})
    return SeasonOut.model_validate(row)


def remove_season(session: Session, principal: Principal, season_id: uuid.UUID, body: ReasonBody, request_id: str) -> None:
    row = session.get(PlannerSeasonDate, season_id, with_for_update=True)
    if row is None:
        raise ApiError("NOT_FOUND")
    meta = {"day": row.day.isoformat(), "band": row.band, "destination_id": str(row.destination_id) if row.destination_id else None}
    session.delete(row)
    session.flush()
    _record(session, principal, "planner_season.removed", "planner_season", season_id, request_id, reason=body.reason, metadata=meta)


# ---- advisories ------------------------------------------------------------------------------------------------

ADVISORY_FIELDS = ["severity", "title_bn", "title_en", "text_bn", "text_en", "effective_on", "valid_until", "source_type",
                   "source_ref", "publisher", "verified_on", "next_review_on", "licence", "researcher", "reviewer",
                   "is_published"]


def list_advisories(session: Session, destination_id: uuid.UUID) -> list[AdvisoryOut]:
    rows = session.scalars(
        select(DestinationAdvisory)
        .where(DestinationAdvisory.destination_id == destination_id)
        .order_by(DestinationAdvisory.valid_until.desc(), DestinationAdvisory.id)
    )
    return [AdvisoryOut.model_validate(r) for r in rows]


def create_advisory(session: Session, principal: Principal, body: AdvisoryCreate, request_id: str) -> AdvisoryOut:
    _destination(session, body.destination_id)
    _not_future(body.verified_on, "verified_on")
    row = DestinationAdvisory(**body.model_dump(), updated_at=utcnow())
    session.add(row)
    session.flush()
    _record(session, principal, "advisory.created", "advisory", row.id, request_id,
            metadata={"after": _snapshot(row, ADVISORY_FIELDS)})
    return AdvisoryOut.model_validate(row)


def _get_advisory(session: Session, advisory_id: uuid.UUID) -> DestinationAdvisory:
    row = session.get(DestinationAdvisory, advisory_id, with_for_update=True)
    if row is None:
        raise ApiError("NOT_FOUND")
    return row


def update_advisory(session: Session, principal: Principal, advisory_id: uuid.UUID, body: AdvisoryUpdate, request_id: str) -> AdvisoryOut:
    row = _get_advisory(session, advisory_id)
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    effective = changes.get("effective_on", row.effective_on)
    until = changes.get("valid_until", row.valid_until)
    if until < effective:
        raise _invalid("valid_until", "BEFORE_EFFECTIVE_ON")
    before = _snapshot(row, ADVISORY_FIELDS)
    for name, value in changes.items():
        setattr(row, name, value)
    row.updated_at = utcnow()
    session.flush()
    _record(session, principal, "advisory.updated", "advisory", row.id, request_id, reason=body.reason,
            metadata={"before": before, "after": _snapshot(row, ADVISORY_FIELDS)})
    return AdvisoryOut.model_validate(row)


def verify_advisory(session: Session, principal: Principal, advisory_id: uuid.UUID, body: AdvisoryVerify, request_id: str) -> AdvisoryOut:
    row = _get_advisory(session, advisory_id)
    verified = body.verified_on or today()
    _not_future(verified, "verified_on")
    before = _snapshot(row, ADVISORY_FIELDS)
    row.verified_on = verified
    row.source_ref = body.source_ref
    if body.next_review_on is not None:
        row.next_review_on = body.next_review_on
    if body.valid_until is not None:
        if body.valid_until < row.effective_on:
            raise _invalid("valid_until", "BEFORE_EFFECTIVE_ON")
        row.valid_until = body.valid_until
    row.updated_at = utcnow()
    session.flush()
    _record(session, principal, "advisory.verified", "advisory", row.id, request_id,
            metadata={"before": before, "after": _snapshot(row, ADVISORY_FIELDS)})
    return AdvisoryOut.model_validate(row)


def expire_advisory(session: Session, principal: Principal, advisory_id: uuid.UUID, body: ReasonBody, request_id: str) -> AdvisoryOut:
    """End an advisory now: it expires yesterday, or is unpublished if it has not started yet."""
    row = _get_advisory(session, advisory_id)
    before = _snapshot(row, ADVISORY_FIELDS)
    yesterday = today() - timedelta(days=1)
    if row.effective_on <= yesterday:
        row.valid_until = min(row.valid_until, yesterday)
    else:
        row.is_published = False
    row.updated_at = utcnow()
    session.flush()
    _record(session, principal, "advisory.expired", "advisory", row.id, request_id, reason=body.reason,
            metadata={"before": before, "after": _snapshot(row, ADVISORY_FIELDS)})
    return AdvisoryOut.model_validate(row)
