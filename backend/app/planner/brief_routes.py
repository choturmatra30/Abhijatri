"""Member routes for Saved Trip Briefs (Gantt E09; Docs/api/API.md 5.24.3).

Sign-in is required for every route and CSRF for every write. Responses are ``no-store`` (they may hold
contacts). ``POST /trip-briefs`` accepts ``Idempotency-Key``; the stored replay holds only the new brief's
id, never its contacts, and the replay rebuilds the response from the row.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import idempotency as idem
from app.auth.sessions import MemberPrincipal, Principal, require_csrf
from app.db import get_session
from app.errors import ApiError
from app.limits import limiter
from app.planner import briefs
from app.planner import schemas as S


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1/trip-briefs", tags=["trip-briefs"], dependencies=[Depends(_no_store)])
DbSession = Annotated[Session, Depends(get_session)]
Writer = Annotated[Principal, Depends(require_csrf)]
IfMatch = Annotated[str | None, Header(alias="If-Match")]


class _CreatedRef(BaseModel):
    id: uuid.UUID


def expected_version(raw: str | None) -> int | None:
    """``If-Match: "3"`` (the ETag of the brief) -> 3. Absent means "do not check"."""
    if raw is None:
        return None
    value = raw.strip().removeprefix("W/").strip('"')
    try:
        return int(value)
    except ValueError as error:
        raise ApiError("VALIDATION_FAILED", field_errors=[{"field": "If-Match", "code": "INVALID_VALUE"}]) from error


def _commit(session: Session) -> None:
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise


@router.get("", response_model=S.TripBriefList)
def list_trip_briefs(
    principal: MemberPrincipal,
    session: DbSession,
    after: Annotated[str | None, Query(max_length=300)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> S.TripBriefList:
    """The member's own briefs, newest change first, with keyset paging."""
    return briefs.list_for(session, principal.user.id, after=after, limit=limit)


@router.post("", response_model=S.TripBrief, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
def create_trip_brief(
    request: Request,
    response: Response,
    body: S.TripBriefCreate,
    principal: Writer,
    session: DbSession,
    idempotency_key: idem.KeyHeader = None,
) -> S.TripBrief | Response:
    """Calculate the estimate on the server and save it with the notes and contacts."""
    key = idem.parse_key(idempotency_key)
    claim = idem.begin(
        session,
        key=key,
        scope=idem.member_scope(principal.user.id),
        endpoint=idem.Endpoint.TRIP_BRIEF_CREATE,
        request_fingerprint=idem.request_fingerprint(method="POST", path={}, body=body),
    )
    if isinstance(claim, idem.Replay):
        session.rollback()
        brief_id = uuid.UUID(str(claim.body["id"]))
        replayed = briefs.full(session, briefs.owned(session, principal.user.id, brief_id))
        response.status_code = claim.status_code
        response.headers["ETag"] = f'"{replayed.version}"'
        return replayed
    try:
        brief = briefs.create(session, principal.user.id, body)
        idem.finish(session, claim, status.HTTP_201_CREATED, _CreatedRef(id=brief.id))
        result = briefs.full(session, brief)
        _commit(session)
    except Exception:
        session.rollback()
        raise
    response.headers["ETag"] = briefs.etag(brief)
    response.headers["Location"] = f"/api/v1/trip-briefs/{brief.id}"
    return result


@router.get("/{brief_id}", response_model=S.TripBrief)
def get_trip_brief(brief_id: uuid.UUID, response: Response, principal: MemberPrincipal, session: DbSession) -> S.TripBrief:
    """One brief with its full estimate snapshot (store it on the device to read it offline)."""
    brief = briefs.owned(session, principal.user.id, brief_id)
    response.headers["ETag"] = briefs.etag(brief)
    return briefs.full(session, brief)


@router.patch("/{brief_id}", response_model=S.TripBrief)
def update_trip_brief(
    brief_id: uuid.UUID,
    body: S.TripBriefUpdate,
    response: Response,
    principal: Writer,
    session: DbSession,
    if_match: IfMatch = None,
) -> S.TripBrief:
    """Change the title, notes or contacts. Send ``If-Match`` with the ETag to avoid overwriting a newer edit."""
    try:
        brief = briefs.update(session, principal.user.id, brief_id, body, expected_version(if_match))
        result = briefs.full(session, brief)
        _commit(session)
    except Exception:
        session.rollback()
        raise
    response.headers["ETag"] = briefs.etag(brief)
    return result


@router.post("/{brief_id}/recalculate", response_model=S.RecalculateResult)
@limiter.limit("20/minute")
def recalculate_trip_brief(
    request: Request,
    brief_id: uuid.UUID,
    response: Response,
    principal: Writer,
    session: DbSession,
    if_match: IfMatch = None,
) -> S.RecalculateResult:
    """Re-run the saved trip against the current catalogue and keep the new snapshot."""
    try:
        result = briefs.recalculate(session, principal.user.id, brief_id, expected_version(if_match))
        _commit(session)
    except Exception:
        session.rollback()
        raise
    response.headers["ETag"] = f'"{result.brief.version}"'
    return result


@router.post("/{brief_id}/copy", response_model=S.TripBrief, status_code=status.HTTP_201_CREATED)
def copy_trip_brief(brief_id: uuid.UUID, response: Response, principal: Writer, session: DbSession) -> S.TripBrief:
    """Duplicate a brief (same snapshot, notes and contacts) to plan a variant."""
    try:
        brief = briefs.copy(session, principal.user.id, brief_id)
        result = briefs.full(session, brief)
        _commit(session)
    except Exception:
        session.rollback()
        raise
    response.headers["ETag"] = briefs.etag(brief)
    response.headers["Location"] = f"/api/v1/trip-briefs/{brief.id}"
    return result


@router.delete("/{brief_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip_brief(brief_id: uuid.UUID, principal: Writer, session: DbSession, if_match: IfMatch = None) -> Response:
    """Delete permanently, contacts included."""
    try:
        briefs.delete(session, principal.user.id, brief_id, expected_version(if_match))
        _commit(session)
    except Exception:
        session.rollback()
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})
