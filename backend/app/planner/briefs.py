"""Saved Trip Briefs (Gantt E09): a member's estimate, notes and optional contacts.

- The server always calculates the estimate itself; a client never submits prices.
- The stored estimate is a full, self-contained snapshot (lines, sources, dates, confidence), so the brief
  reads the same later and offline, even after the catalogue changes. ``recalculate`` replaces it on request.
- Contacts are personal data: sealed with ``app.fieldcrypt`` (AAD bound to the row and field), never logged,
  never in an audit row, and destroyed with the row (hard delete).
- Another member's brief answers 404, never 403, so ids cannot be probed.
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app import fieldcrypt
from app.errors import ApiError
from app.models import User
from app.planner import catalogue as C
from app.planner import schemas as S
from app.planner import service
from app.planner.models import TripBrief

MAX_BRIEFS_PER_MEMBER = 50


def _aad(brief_id: uuid.UUID) -> str:
    return f"trip_brief:{brief_id}:contacts"


def _seal_contacts(brief_id: uuid.UUID, contacts: list[S.BriefContact]) -> bytes | None:
    if not contacts:
        return None
    payload = json.dumps([c.model_dump() for c in contacts], ensure_ascii=False, separators=(",", ":"))
    return fieldcrypt.seal(payload, aad=_aad(brief_id))


def _open_contacts(brief: TripBrief) -> list[S.BriefContact]:
    if brief.contacts_enc is None:
        return []
    try:
        raw = fieldcrypt.open_text(brief.contacts_enc, aad=_aad(brief.id))
    except fieldcrypt.SealError as error:
        raise ApiError("SERVICE_UNAVAILABLE") from error
    return [S.BriefContact(**c) for c in json.loads(raw or "[]")]


def _check_limit(session: Session, owner_id: uuid.UUID) -> None:
    """Refuse a new brief at the limit. The owner's row is locked first, so two saves at the same moment
    queue up and cannot both pass the count (no 51st brief)."""
    session.scalar(select(User.id).where(User.id == owner_id).with_for_update())
    count = session.scalar(select(func.count()).select_from(TripBrief).where(TripBrief.owner_user_id == owner_id))
    if (count or 0) >= MAX_BRIEFS_PER_MEMBER:
        raise ApiError("TRIP_BRIEF_LIMIT")


def owned(session: Session, owner_id: uuid.UUID, brief_id: uuid.UUID, *, lock: bool = False) -> TripBrief:
    query = select(TripBrief).where(TripBrief.id == brief_id, TripBrief.owner_user_id == owner_id)
    if lock:
        query = query.with_for_update()
    brief = session.scalars(query).first()
    if brief is None:
        raise ApiError("NOT_FOUND")
    return brief


def _check_version(brief: TripBrief, expected: int | None) -> None:
    if expected is not None and expected != brief.version:
        raise ApiError("EDIT_CONFLICT")


def _current_catalogue_version(session: Session, destination_id: uuid.UUID, cache: dict[uuid.UUID, str | None]) -> str | None:
    if destination_id not in cache:
        try:
            cache[destination_id] = C.load(session, destination_id).version
        except C.CatalogueNotFound:
            cache[destination_id] = None
    return cache[destination_id]


def summary(session: Session, brief: TripBrief, cache: dict[uuid.UUID, str | None] | None = None) -> S.TripBriefSummary:
    estimate = S.EstimateResult.model_validate(brief.estimate)
    current = _current_catalogue_version(session, brief.destination_id, cache if cache is not None else {})
    return S.TripBriefSummary(
        id=brief.id,
        title=brief.title,
        destination=estimate.destination,
        start_date=estimate.trip.start_date,
        days=estimate.trip.days,
        party=estimate.trip.party,
        tier=estimate.trip.tier,
        display_total_expected=estimate.display_total.expected,
        display_per_person_expected=estimate.display_per_person.expected,
        confidence_label=estimate.confidence.label,
        rules_version=brief.rules_version,
        catalogue_version=brief.catalogue_version,
        catalogue_changed=None if current is None else current != brief.catalogue_version,
        is_demo=estimate.is_demo,
        version=brief.version,
        created_at=brief.created_at,
        updated_at=brief.updated_at,
    )


def full(session: Session, brief: TripBrief) -> S.TripBrief:
    base = summary(session, brief)
    return S.TripBrief(
        **base.model_dump(),
        notes=brief.notes,
        contacts=_open_contacts(brief),
        estimate=S.EstimateResult.model_validate(brief.estimate),
    )


def create(session: Session, owner_id: uuid.UUID, body: S.TripBriefCreate) -> TripBrief:
    _check_limit(session, owner_id)
    estimate = service.calculate(session, body.trip)
    brief_id = uuid.uuid4()
    brief = TripBrief(
        id=brief_id,
        owner_user_id=owner_id,
        destination_id=body.trip.destination_id,
        title=body.title.strip(),
        inputs=body.trip.model_dump(mode="json"),
        estimate=estimate.model_dump(mode="json"),
        rules_version=estimate.rules_version,
        catalogue_version=estimate.catalogue_version,
        notes=body.notes,
        contacts_enc=_seal_contacts(brief_id, body.contacts),
    )
    session.add(brief)
    session.flush()
    return brief


def update(session: Session, owner_id: uuid.UUID, brief_id: uuid.UUID, body: S.TripBriefUpdate, expected: int | None) -> TripBrief:
    brief = owned(session, owner_id, brief_id, lock=True)
    _check_version(brief, expected)
    fields = body.model_fields_set
    if "title" in fields and body.title is not None:
        brief.title = body.title.strip()
    if "notes" in fields:
        brief.notes = body.notes
    if "contacts" in fields:
        brief.contacts_enc = _seal_contacts(brief.id, body.contacts or [])
    session.flush()
    return brief


def recalculate(session: Session, owner_id: uuid.UUID, brief_id: uuid.UUID, expected: int | None) -> S.RecalculateResult:
    """Re-run the saved inputs against today's catalogue. A start date now in the past is refused (422)."""
    brief = owned(session, owner_id, brief_id, lock=True)
    _check_version(brief, expected)
    previous = S.EstimateResult.model_validate(brief.estimate)
    request = S.EstimateRequest.model_validate(brief.inputs)
    estimate = service.calculate(session, request)
    brief.estimate = estimate.model_dump(mode="json")
    brief.rules_version = estimate.rules_version
    brief.catalogue_version = estimate.catalogue_version
    session.flush()
    return S.RecalculateResult(
        brief=full(session, brief),
        previous_display_total=previous.display_total,
        previous_catalogue_version=previous.catalogue_version,
        changed=previous.display_total != estimate.display_total or previous.catalogue_version != estimate.catalogue_version,
    )


def copy(session: Session, owner_id: uuid.UUID, brief_id: uuid.UUID) -> TripBrief:
    source = owned(session, owner_id, brief_id)
    _check_limit(session, owner_id)
    new_id = uuid.uuid4()
    title = source.title if len(source.title) > 112 else f"{source.title} (copy)"
    brief = TripBrief(
        id=new_id,
        owner_user_id=owner_id,
        destination_id=source.destination_id,
        title=title[:120],
        inputs=source.inputs,
        estimate=source.estimate,
        rules_version=source.rules_version,
        catalogue_version=source.catalogue_version,
        notes=source.notes,
        contacts_enc=_seal_contacts(new_id, _open_contacts(source)),  # resealed: the AAD names the new row
    )
    session.add(brief)
    session.flush()
    return brief


def delete(session: Session, owner_id: uuid.UUID, brief_id: uuid.UUID, expected: int | None) -> None:
    brief = owned(session, owner_id, brief_id, lock=True)
    _check_version(brief, expected)
    session.delete(brief)
    session.flush()


def _encode_cursor(brief: TripBrief) -> str:
    raw = json.dumps([brief.updated_at.isoformat(), str(brief.id)]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        updated, brief_id = json.loads(base64.urlsafe_b64decode(padded))
        return datetime.fromisoformat(updated), uuid.UUID(brief_id)
    except (ValueError, TypeError) as error:
        raise ApiError("INVALID_CURSOR") from error


def list_for(session: Session, owner_id: uuid.UUID, *, after: str | None, limit: int) -> S.TripBriefList:
    query = select(TripBrief).where(TripBrief.owner_user_id == owner_id)
    if after:
        updated, brief_id = _decode_cursor(after)
        query = query.where(
            or_(TripBrief.updated_at < updated, and_(TripBrief.updated_at == updated, TripBrief.id < brief_id))
        )
    rows = list(session.scalars(query.order_by(TripBrief.updated_at.desc(), TripBrief.id.desc()).limit(limit + 1)))
    cache: dict[uuid.UUID, str | None] = {}
    items = [summary(session, b, cache) for b in rows[:limit]]
    return S.TripBriefList(items=items, next_cursor=_encode_cursor(rows[limit - 1]) if len(rows) > limit else None)


def etag(brief: TripBrief) -> str:
    return f'"{brief.version}"'
