"""Staff routes for the planner catalogue, season calendar and destination advisories (Gantt E10;
Docs/api/API.md 5.24.4).

Moderators and superadmins only (``staff_principal`` audits a refused role as ``denied.*``). Every write is
one transaction with its audit row; ``no-store`` on every response. Edits of versioned rows take
``If-Match: "<version>"`` and answer ``409 EDIT_CONFLICT`` when it is stale.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.orm import Session

from app import idempotency as idem
from app.auth.sessions import Principal, staff_principal
from app.db import get_session
from app.planner import admin as A
from app.planner import catalogue as C
from app.planner import rules as R
from app.planner.brief_routes import expected_version
from app.planner.service import today


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1/admin", tags=["admin-planner"], dependencies=[Depends(_no_store)])
Staff = Annotated[Principal, Depends(staff_principal("moderator", "superadmin"))]
DbSession = Annotated[Session, Depends(get_session)]
IfMatch = Annotated[str | None, Header(alias="If-Match")]


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "-"))


def _unit[T](session: Session, work: Callable[[], T]) -> T:
    """One unit of work: commit with its audit row, or roll everything back."""
    try:
        result = work()
        session.commit()
        return result
    except Exception:
        session.rollback()
        raise


# ---- items ----------------------------------------------------------------------------------------------------


@router.get("/planner/items", response_model=list[A.ItemOut])
def list_items(principal: Staff, session: DbSession, destination_id: uuid.UUID | None = None) -> list[A.ItemOut]:
    return A.list_items(session, destination_id)


@router.post("/planner/items", response_model=A.ItemOut, status_code=status.HTTP_201_CREATED)
def create_item(body: A.ItemCreate, request: Request, principal: Staff, session: DbSession) -> A.ItemOut:
    return _unit(session, lambda: A.create_item(session, principal, body, _request_id(request)))


@router.patch("/planner/items/{item_id}", response_model=A.ItemOut)
def update_item(item_id: uuid.UUID, body: A.ItemUpdate, request: Request, principal: Staff, session: DbSession) -> A.ItemOut:
    return _unit(session, lambda: A.update_item(session, principal, item_id, body, _request_id(request)))


# ---- price records ------------------------------------------------------------------------------------------


@router.get("/planner/records", response_model=list[A.RecordOut])
def list_records(
    principal: Staff,
    session: DbSession,
    destination_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    tier: R.Tier | None = None,
    record_status: Annotated[str | None, Query(alias="status", pattern="^(draft|published|retired)$")] = None,
    freshness: Annotated[str | None, Query(pattern="^(fresh|stale|expired)$")] = None,
    is_demo: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[A.RecordOut]:
    return A.list_records(
        session, destination_id=destination_id, item_id=item_id, tier=tier, status=record_status,
        freshness=freshness, is_demo=is_demo, limit=limit, offset=offset,
    )


@router.post("/planner/records", response_model=A.RecordOut, status_code=status.HTTP_201_CREATED)
def create_record(
    body: A.RecordCreate, request: Request, response: Response, principal: Staff, session: DbSession,
    idempotency_key: idem.KeyHeader = None,
) -> Any:
    claim = idem.begin(
        session,
        key=idem.parse_key(idempotency_key),
        scope=idem.member_scope(principal.user.id),
        endpoint=idem.Endpoint.PLANNER_RECORD_CREATE,
        request_fingerprint=idem.request_fingerprint(method="POST", path={}, body=body),
    )
    if isinstance(claim, idem.Replay):
        session.rollback()
        return idem.replay_response(claim)

    def work() -> A.RecordOut:
        created = A.create_record(session, principal, body, _request_id(request))
        idem.finish(session, claim, status.HTTP_201_CREATED, created)
        return created

    created = _unit(session, work)
    response.headers["ETag"] = f'"{created.version}"'
    return created


@router.patch("/planner/records/{record_id}", response_model=A.RecordOut)
def update_record(record_id: uuid.UUID, body: A.RecordUpdate, request: Request, response: Response,
                  principal: Staff, session: DbSession, if_match: IfMatch = None) -> A.RecordOut:
    out = _unit(session, lambda: A.update_record(session, principal, record_id, body, expected_version(if_match), _request_id(request)))
    response.headers["ETag"] = f'"{out.version}"'
    return out


@router.post("/planner/records/{record_id}/publish", response_model=A.RecordOut)
def publish_record(record_id: uuid.UUID, request: Request, response: Response, principal: Staff, session: DbSession,
                   if_match: IfMatch = None) -> A.RecordOut:
    out = _unit(session, lambda: A.publish_record(session, principal, record_id, expected_version(if_match), _request_id(request)))
    response.headers["ETag"] = f'"{out.version}"'
    return out


@router.post("/planner/records/{record_id}/retire", response_model=A.RecordOut)
def retire_record(record_id: uuid.UUID, body: A.ReasonBody, request: Request, response: Response, principal: Staff,
                  session: DbSession, if_match: IfMatch = None) -> A.RecordOut:
    out = _unit(session, lambda: A.retire_record(session, principal, record_id, body, expected_version(if_match), _request_id(request)))
    response.headers["ETag"] = f'"{out.version}"'
    return out


@router.post("/planner/records/{record_id}/verify", response_model=A.RecordOut)
def verify_record(record_id: uuid.UUID, body: A.VerifyBody, request: Request, response: Response, principal: Staff,
                  session: DbSession, if_match: IfMatch = None) -> A.RecordOut:
    out = _unit(session, lambda: A.verify_record(session, principal, record_id, body, expected_version(if_match), _request_id(request)))
    response.headers["ETag"] = f'"{out.version}"'
    return out


# ---- season calendar and coverage ---------------------------------------------------------------------------


@router.get("/planner/season-dates", response_model=list[A.SeasonOut])
def list_season(principal: Staff, session: DbSession, destination_id: uuid.UUID | None = None,
                start: Annotated[date | None, Query(alias="from")] = None,
                end: Annotated[date | None, Query(alias="to")] = None) -> list[A.SeasonOut]:
    return A.list_season(session, destination_id, start, end)


@router.post("/planner/season-dates", response_model=A.SeasonOut, status_code=status.HTTP_201_CREATED)
def add_season(body: A.SeasonCreate, request: Request, principal: Staff, session: DbSession) -> A.SeasonOut:
    return _unit(session, lambda: A.add_season(session, principal, body, _request_id(request)))


@router.delete("/planner/season-dates/{season_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_season(season_id: uuid.UUID, body: A.ReasonBody, request: Request, principal: Staff, session: DbSession) -> Response:
    _unit(session, lambda: A.remove_season(session, principal, season_id, body, _request_id(request)))
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})


@router.get("/planner/coverage")
def coverage(principal: Staff, session: DbSession, destination_id: uuid.UUID | None = None) -> dict[str, Any]:
    """Every active item x tier with the state of its best published record: missing, expired, stale, demo, fresh."""
    rows = C.coverage(session, today(), [destination_id] if destination_id else None)
    return {"as_of": today().isoformat(), "items": rows}


# ---- destination advisories ---------------------------------------------------------------------------------


@router.get("/advisories", response_model=list[A.AdvisoryOut])
def list_advisories(principal: Staff, session: DbSession, destination_id: uuid.UUID) -> list[A.AdvisoryOut]:
    return A.list_advisories(session, destination_id)


@router.post("/advisories", response_model=A.AdvisoryOut, status_code=status.HTTP_201_CREATED)
def create_advisory(body: A.AdvisoryCreate, request: Request, principal: Staff, session: DbSession) -> A.AdvisoryOut:
    return _unit(session, lambda: A.create_advisory(session, principal, body, _request_id(request)))


@router.patch("/advisories/{advisory_id}", response_model=A.AdvisoryOut)
def update_advisory(advisory_id: uuid.UUID, body: A.AdvisoryUpdate, request: Request, principal: Staff, session: DbSession) -> A.AdvisoryOut:
    return _unit(session, lambda: A.update_advisory(session, principal, advisory_id, body, _request_id(request)))


@router.post("/advisories/{advisory_id}/verify", response_model=A.AdvisoryOut)
def verify_advisory(advisory_id: uuid.UUID, body: A.AdvisoryVerify, request: Request, principal: Staff, session: DbSession) -> A.AdvisoryOut:
    return _unit(session, lambda: A.verify_advisory(session, principal, advisory_id, body, _request_id(request)))


@router.post("/advisories/{advisory_id}/expire", response_model=A.AdvisoryOut)
def expire_advisory(advisory_id: uuid.UUID, body: A.ReasonBody, request: Request, principal: Staff, session: DbSession) -> A.AdvisoryOut:
    return _unit(session, lambda: A.expire_advisory(session, principal, advisory_id, body, _request_id(request)))
