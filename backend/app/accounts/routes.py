"""Delete my account (``/api/v1/me/deletion``)."""

import contextlib
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.accounts import service
from app.auth.gotrue import GoTrueClient, GoTrueError, GoTrueUnavailable, get_gotrue
from app.auth.sessions import (
    MemberPrincipal,
    Principal,
    clear_session_cookies,
    require_csrf,
    require_recent_auth,
)
from app.db import get_session
from app.limits import limiter


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1/me/deletion", tags=["account"], dependencies=[Depends(_no_store)])
DbSession = Annotated[Session, Depends(get_session)]
Writer = Annotated[Principal, Depends(require_csrf)]
GoTrue = Annotated[GoTrueClient, Depends(get_gotrue)]


class BlockingTour(BaseModel):
    public_id: str
    title: str


class Blocker(BaseModel):
    code: Literal["STAFF_ROLE", "TOUR_CREATOR", "ONGOING_TOUR"]
    tours: list[BlockingTour]


class DeletionStatus(BaseModel):
    can_delete: bool
    blockers: list[Blocker]


class DeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation: Literal["DELETE"]


class Deleted(BaseModel):
    status: Literal["deleted"] = "deleted"


@router.get("", response_model=DeletionStatus)
def deletion_status(principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    """Whether the account can be deleted now, and what has to be settled first."""
    return service.status(session, principal.user.id)


@router.post("", response_model=Deleted)
@limiter.limit("10/hour")
def delete_my_account(request: Request, response: Response, body: DeletionRequest, principal: Writer, session: DbSession, gotrue: GoTrue) -> Deleted:
    """At once and for good: there is no waiting period and no way back."""
    require_recent_auth(principal)
    access_token = principal.access_token
    try:
        service.delete_account(session, principal, request_id=getattr(request.state, "request_id", None))
        session.commit()
    except Exception:
        session.rollback()
        raise
    with contextlib.suppress(GoTrueError, GoTrueUnavailable):
        gotrue.sign_out(access_token)
    clear_session_cookies(response)
    return Deleted()
