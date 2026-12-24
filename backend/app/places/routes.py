"""Places API (#266; API.md 5.28): public reads with the shared cache rules, and "Report wrong info"."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import abuse
from app.auth.sessions import Principal, require_csrf
from app.config import get_settings
from app.db import get_session
from app.destination_api import _public
from app.destination_services import DestinationNotFound
from app.errors import ApiError
from app.limits import guest_submit_limit, limiter
from app.places import reports, service
from app.places.schemas import (
    AnonymousInfoReportIn,
    InfoReportCreated,
    InfoReportIn,
    PlaceDetail,
    PlaceList,
    Received,
)
from app.public_reports import _gate
from app.turnstile import ACTION_GUEST_REPORT, TurnstileDep

router = APIRouter(prefix="/api/v1", tags=["places"])
DbSession = Annotated[Session, Depends(get_session)]
Writer = Annotated[Principal, Depends(require_csrf)]
PlaceRef = Annotated[str, Path(min_length=1, max_length=80, description="The place's slug, or its id")]


@router.get("/destinations/{destination_id}/places", response_model=PlaceList)
def list_places(request: Request, response: Response, destination_id: uuid.UUID, session: DbSession) -> BaseModel | Response:
    try:
        return _public(request, response, service.list_places(session, destination_id))
    except DestinationNotFound as error:
        raise ApiError("NOT_FOUND") from error


@router.get("/destinations/{destination_id}/places/{place}", response_model=PlaceDetail)
def get_place(
    request: Request, response: Response, destination_id: uuid.UUID, place: PlaceRef, session: DbSession
) -> BaseModel | Response:
    try:
        return _public(request, response, service.place_detail(session, destination_id, place))
    except DestinationNotFound as error:
        raise ApiError("NOT_FOUND") from error


@router.post("/place-info-reports/{target_type}/{target_id}", status_code=status.HTTP_201_CREATED, response_model=InfoReportCreated)
def report_wrong_info(
    target_type: Literal["place", "listing"],
    target_id: uuid.UUID,
    body: InfoReportIn,
    response: Response,
    principal: Writer,
    session: DbSession,
    sessions: abuse.CounterSessions,
) -> InfoReportCreated:
    """A signed-in member says a fact about a place or listing is wrong. Staff decide; the record does not change."""
    response.headers["Cache-Control"] = "no-store"
    abuse.enforce(
        sessions,
        abuse.member_report_checks(get_settings(), abuse.member_key(principal.user.id), abuse.member_key(principal.user.id, target_id)),
    )
    try:
        report = reports.create_member_report(
            session, principal, target_type=target_type, target_id=target_id, reason=body.reason_code, note=body.note
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return InfoReportCreated(report_id=report.id, state=report.state, created_at=report.created_at)


@router.post("/public/place-info-reports", status_code=status.HTTP_202_ACCEPTED, response_model=Received)
@limiter.limit(guest_submit_limit)
def report_wrong_info_anonymously(
    request: Request,
    body: AnonymousInfoReportIn,
    sessions: abuse.CounterSessions,
    verify_challenge: TurnstileDep,
    session: Session = Depends(get_session),
) -> Received:
    """A visitor's report. Always ``202``, so the answer never tells whether the record exists or was reported before."""
    scope = _gate(request, sessions, verify_challenge, body.turnstile_token, ACTION_GUEST_REPORT)
    try:
        reports.create_anonymous_report(
            session, target_type=body.target_type, target_id=body.target_id, reason=body.reason_code, note=body.note, scope=scope
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return Received(received=True)
