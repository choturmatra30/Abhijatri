"""HTTP for real trip costs (#267; Docs/api/API.md 5.25): the member's quick cost form and the staff queue."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app import abuse
from app.abuse import CounterSessions
from app.admin import cases
from app.auth.sessions import Principal, staff_principal
from app.db import get_session
from app.errors import ApiError
from app.ledgers import candidates, policy
from app.ledgers.routes import Writer, _key, _private

DbSession = Annotated[Session, Depends(get_session)]
Staff = Annotated[Principal, Depends(staff_principal("moderator", "superadmin"))]
router = APIRouter(prefix="/api/v1", tags=["trip-costs"], dependencies=[Depends(_private)])
FORMS_HOUR = abuse.Rule("trip_cost_forms_hour", abuse.HOUR, 10)
FORMS_DAY = abuse.Rule("trip_cost_forms_day", abuse.DAY, 20)


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "-"))


@router.post("/trip-costs", status_code=status.HTTP_201_CREATED)
def quick_cost_form(body: candidates.QuickFormIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> dict[str, bool]:
    if not policy.feature_on():
        raise ApiError("NOT_FOUND")
    cases.ensure_not_restricted(session, principal.user.id)
    key = _key(principal)
    abuse.enforce(sessions, [(FORMS_HOUR, key), (FORMS_DAY, key)])
    with session.begin_nested():
        candidates.submit_quick_form(session, principal.user.id, body)
    session.commit()
    return {"received": True}


@router.get("/admin/cost-candidates")
def list_candidates(
    principal: Staff,
    session: DbSession,
    candidate_status: Annotated[str, Query(alias="status", pattern="^(NEW|USED|DISMISSED)$")] = "NEW",
    origin: Annotated[str | None, Query(pattern="^(LEDGER|QUICK_FORM)$")] = None,
    destination_id: uuid.UUID | None = None,
    after: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> dict[str, Any]:
    return candidates.staff_list(session, status=candidate_status, origin=origin, destination_id=destination_id, after=after, limit=limit)


@router.post("/admin/cost-candidates/{candidate_id}/use", status_code=status.HTTP_201_CREATED)
def use_candidate(candidate_id: uuid.UUID, body: candidates.UseIn, request: Request, principal: Staff, session: DbSession) -> dict[str, Any]:
    result = candidates.use(session, principal, candidate_id, body, _request_id(request))
    session.commit()
    return result


@router.post("/admin/cost-candidates/{candidate_id}/dismiss")
def dismiss_candidate(candidate_id: uuid.UUID, body: candidates.DecisionIn, request: Request, principal: Staff, session: DbSession) -> dict[str, Any]:
    result = candidates.dismiss(session, principal, candidate_id, body, _request_id(request))
    session.commit()
    return result


@router.post("/admin/cost-candidates/{candidate_id}/seal")
def seal_candidate(candidate_id: uuid.UUID, body: candidates.DecisionIn, request: Request, principal: Staff, session: DbSession) -> dict[str, Any]:
    result = candidates.seal(session, principal, candidate_id, body, _request_id(request))
    session.commit()
    return result
