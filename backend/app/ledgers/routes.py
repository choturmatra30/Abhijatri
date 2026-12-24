"""Cost Splitter HTTP API (Features/Cost-Splitter-System-Design.md 12).

A thin transport layer over ``app.ledgers.service``. Conventions (12.1): every response is private
(``Cache-Control: no-store``); reads need the member session, writes also the CSRF token; every write takes
an ``Idempotency-Key`` that a client keeps across retries of one action (B2), and creates also carry a
permanent ``client_id``; unknown body fields are refused; strangers get ``404``. One API serves both ledger
kinds. Limits (14.6) use the durable per-member counters of ``app.abuse``, with the IP limiter in front of
reads.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import abuse, crypto
from app import idempotency as idem
from app.abuse import CounterSessions
from app.auth.sessions import MemberPrincipal, Principal, require_csrf
from app.db import get_session
from app.errors import ApiError
from app.ledgers import invitations, plan, policy, service
from app.ledgers import schemas as S
from app.limits import limiter

DbSession = Annotated[Session, Depends(get_session)]
Writer = Annotated[Principal, Depends(require_csrf)]


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1", tags=["ledgers"], dependencies=[Depends(_private)])

# 14.6, per member (durable counters; the IP limiter only filters bursts)
WRITES_MINUTE = abuse.Rule("ledger_writes_minute", 60, 60)
WRITES_DAY = abuse.Rule("ledger_writes_day", abuse.DAY, 1000)
CREATES_DAY = abuse.Rule("ledger_creates_day", abuse.DAY, 10)
ACCEPTS_HOUR = abuse.Rule("ledger_accepts_hour", abuse.HOUR, 10)
CHANGES_MINUTE = abuse.Rule("ledger_changes_minute", 60, 30)
READ_LIMIT = "120/minute"


def _key(principal: Principal) -> bytes:
    return crypto.digest("abhijatri:ledger-limits:v1", crypto.current_key_id(), str(principal.user.id))


def _limit(sessions: abuse.SessionFactory, principal: Principal, *extra: abuse.Rule) -> None:
    key = _key(principal)
    abuse.enforce(sessions, [(WRITES_MINUTE, key), (WRITES_DAY, key), *((rule, key) for rule in extra)])


def _run(
    session: Session,
    principal: Principal,
    key_header: str | None,
    endpoint: str,
    method: str,
    path: dict[str, Any],
    body: Any,
    work: Callable[[], tuple[dict[str, Any], int]],
) -> Any:
    """One transaction: reserve or replay the Idempotency-Key (API 3), do the work, store the answer."""
    payload = body.model_dump(mode="json", exclude_unset=True) if body is not None else None
    try:
        claim = idem.begin(
            session,
            key=idem.parse_key(key_header),
            scope=idem.member_scope(principal.user.id),
            endpoint=endpoint,
            request_fingerprint=idem.fingerprint_json(method=method, path=path, body=payload),
        )
        if isinstance(claim, idem.Replay):
            session.rollback()
            return idem.replay_response(claim)
        result, status = work()
        idem.finish_json(session, claim, status, result)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return JSONResponse(result, status_code=status, headers={"Cache-Control": "no-store"})


def _plain(session: Session, work: Callable[[], dict[str, Any]], status: int = 200) -> Any:
    try:
        result = work()
        session.commit()
    except Exception:
        session.rollback()
        raise
    return JSONResponse(result, status_code=status, headers={"Cache-Control": "no-store"})


def _actor(session: Session, principal: Principal, ledger_id: uuid.UUID, *, lock: bool = False) -> service.Actor:
    return service.open_ledger(session, principal.user.id, ledger_id, lock=lock)


# ---------------------------------------------------------------- ledgers


@router.post("/ledgers", status_code=201)
def create_ledger(body: S.LedgerCreate, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    if not policy.feature_on():
        raise ApiError("NOT_FOUND")  # before counting anything
    _limit(sessions, principal, CREATES_DAY)
    created: dict[str, str] = {}

    def work() -> tuple[dict[str, Any], int]:
        result = service.create_ledger(session, principal.user, body)
        created["id"] = result["ledger"]["id"]
        return result, 201

    response = _run(session, principal, idempotency_key, idem.Endpoint.LEDGER_CREATE, "POST", {}, body, work)
    if created:
        response.headers["Location"] = f"/api/v1/ledgers/{created['id']}"
    return response


@router.get("/ledgers")
@limiter.limit(READ_LIMIT)
def my_ledgers(
    request: Request,
    response: Response,
    principal: MemberPrincipal,
    session: DbSession,
    state: str | None = None,
    after: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    return service.list_ledgers(session, principal.user.id, state=state, after=after, limit=limit)


@router.get("/ledgers/{ledger_id}")
@limiter.limit(READ_LIMIT)
def get_ledger(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    return service.summary(session, _actor(session, principal, ledger_id))


@router.patch("/ledgers/{ledger_id}")
def patch_ledger(ledger_id: uuid.UUID, body: S.LedgerPatch, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.patch_ledger(session, _actor(session, principal, ledger_id, lock=True), body))


@router.post("/ledgers/{ledger_id}/close")
def close_ledger(ledger_id: uuid.UUID, body: S.CloseIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.close_ledger(session, _actor(session, principal, ledger_id, lock=True), body))


@router.post("/ledgers/{ledger_id}/reopen")
def reopen_ledger(ledger_id: uuid.UUID, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.reopen_ledger(session, _actor(session, principal, ledger_id, lock=True)))


@router.get("/ledgers/{ledger_id}/activity")
@limiter.limit(READ_LIMIT)
def ledger_activity(
    request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession,
    before_seq: int | None = Query(default=None, ge=1), limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    return service.activity(session, _actor(session, principal, ledger_id), before_seq=before_seq, limit=limit)


# ---------------------------------------------------------------- participants and invitations


@router.post("/ledgers/{ledger_id}/participants", status_code=201)
def add_participant(ledger_id: uuid.UUID, body: S.ParticipantCreate, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.add_participant(session, _actor(session, principal, ledger_id, lock=True), body), 201)


@router.patch("/ledgers/{ledger_id}/participants/{participant_id}")
def patch_participant(ledger_id: uuid.UUID, participant_id: uuid.UUID, body: S.ParticipantPatch, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.patch_participant(session, _actor(session, principal, ledger_id, lock=True), participant_id, body))


@router.get("/ledgers/{ledger_id}/participants/{participant_id}/balance")
@limiter.limit(READ_LIMIT)
def participant_balance(request: Request, response: Response, ledger_id: uuid.UUID, participant_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    return service.balance_breakdown(session, _actor(session, principal, ledger_id), participant_id)


@router.post("/ledgers/{ledger_id}/invitations", status_code=201)
def create_invitation(ledger_id: uuid.UUID, body: S.InvitationCreate, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: invitations.create(session, _actor(session, principal, ledger_id, lock=True), body), 201)


@router.get("/ledgers/{ledger_id}/invitations")
@limiter.limit(READ_LIMIT)
def list_invitations(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    return invitations.list_for(session, _actor(session, principal, ledger_id))


@router.patch("/ledgers/{ledger_id}/invitations/{invitation_id}")
def revoke_invitation(ledger_id: uuid.UUID, invitation_id: uuid.UUID, body: S.InvitationPatch, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: invitations.revoke(session, _actor(session, principal, ledger_id, lock=True), invitation_id))


@router.post("/ledger-invitations/preview")
@limiter.limit("30/minute")
def preview_invitation(request: Request, response: Response, body: S.TokenIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> dict[str, Any]:
    abuse.enforce(sessions, [(ACCEPTS_HOUR, _key(principal))])  # previews count against the same guess budget
    return invitations.preview(session, body.token)


@router.post("/ledger-invitations/accept")
def accept_invitation(body: S.TokenIn, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    abuse.enforce(sessions, [(ACCEPTS_HOUR, _key(principal))])  # 10 attempts an hour, counted before the work
    return _run(session, principal, idempotency_key, idem.Endpoint.LEDGER_INVITATION_ACCEPT, "POST", {}, body, lambda: (invitations.accept(session, principal.user, body.token), 200))


# ---------------------------------------------------------------- expenses, flags and corrections


@router.get("/ledgers/{ledger_id}/expenses")
@limiter.limit(READ_LIMIT)
def list_expenses(
    request: Request,
    response: Response,
    ledger_id: uuid.UUID,
    principal: MemberPrincipal,
    session: DbSession,
    after: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    category: str | None = Query(default=None, max_length=30),
    payer: uuid.UUID | None = None,
    participant: uuid.UUID | None = None,
    day: date | None = None,
    include_deleted: bool = False,
) -> dict[str, Any]:
    actor = _actor(session, principal, ledger_id)
    return service.list_expenses(session, actor, after=after, limit=limit, category=category, payer=payer, participant=participant, day=day, include_deleted=include_deleted)


@router.post("/ledgers/{ledger_id}/expenses", status_code=201)
def add_expense(ledger_id: uuid.UUID, body: S.ExpenseCreate, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_EXPENSE_CREATE, "POST", {"ledger_id": ledger_id}, body,
        lambda: service.add_expense(session, _actor(session, principal, ledger_id, lock=True), body),
    )


@router.get("/ledgers/{ledger_id}/expenses/{expense_id}")
@limiter.limit(READ_LIMIT)
def expense_detail(request: Request, response: Response, ledger_id: uuid.UUID, expense_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    return service.expense_detail(session, _actor(session, principal, ledger_id), expense_id)


@router.patch("/ledgers/{ledger_id}/expenses/{expense_id}")
def edit_expense(ledger_id: uuid.UUID, expense_id: uuid.UUID, body: S.ExpenseEdit, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_EXPENSE_EDIT, "PATCH", {"ledger_id": ledger_id, "expense_id": expense_id}, body,
        lambda: (service.edit_expense(session, _actor(session, principal, ledger_id, lock=True), expense_id, body), 200),
    )


@router.post("/ledgers/{ledger_id}/expenses/{expense_id}/flag")
def flag_expense(ledger_id: uuid.UUID, expense_id: uuid.UUID, body: S.FlagIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    _limit(sessions, principal)
    return _plain(session, lambda: service.flag_expense(session, _actor(session, principal, ledger_id, lock=True), expense_id, body))


@router.post("/ledgers/{ledger_id}/expenses/{expense_id}/corrections", status_code=201)
def request_correction(ledger_id: uuid.UUID, expense_id: uuid.UUID, body: S.CorrectionCreate, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_CORRECTION_CREATE, "POST", {"ledger_id": ledger_id, "expense_id": expense_id}, body,
        lambda: (service.request_correction(session, _actor(session, principal, ledger_id, lock=True), expense_id, body), 201),
    )


@router.get("/ledgers/{ledger_id}/corrections")
@limiter.limit(READ_LIMIT)
def list_corrections(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession, state: str | None = Query(default=None, max_length=12)) -> dict[str, Any]:
    return service.list_corrections(session, _actor(session, principal, ledger_id), state)


@router.post("/ledgers/{ledger_id}/corrections/{correction_id}/answer")
def answer_correction(ledger_id: uuid.UUID, correction_id: uuid.UUID, body: S.CorrectionAnswer, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_CORRECTION_ANSWER, "POST", {"ledger_id": ledger_id, "correction_id": correction_id}, body,
        lambda: (service.answer_correction(session, _actor(session, principal, ledger_id, lock=True), correction_id, body), 200),
    )


# ---------------------------------------------------------------- settlements


@router.post("/ledgers/{ledger_id}/settlements", status_code=201)
def record_settlement(ledger_id: uuid.UUID, body: S.SettlementCreate, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_SETTLEMENT_CREATE, "POST", {"ledger_id": ledger_id}, body,
        lambda: service.record_settlement(session, _actor(session, principal, ledger_id, lock=True), body),
    )


@router.post("/ledgers/{ledger_id}/settlements/{settlement_id}/answer")
def answer_settlement(ledger_id: uuid.UUID, settlement_id: uuid.UUID, body: S.SettlementAnswer, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)
    return _run(
        session, principal, idempotency_key, idem.Endpoint.LEDGER_SETTLEMENT_ANSWER, "POST", {"ledger_id": ledger_id, "settlement_id": settlement_id}, body,
        lambda: (service.answer_settlement(session, _actor(session, principal, ledger_id, lock=True), settlement_id, body), 200),
    )


@router.get("/ledgers/{ledger_id}/settlements")
@limiter.limit(READ_LIMIT)
def list_settlements(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession, state: str | None = Query(default=None, max_length=12)) -> dict[str, Any]:
    return service.list_settlements(session, _actor(session, principal, ledger_id), state)


# ---------------------------------------------------------------- plan, sync and reports


@router.put("/ledgers/{ledger_id}/plan")
def put_plan(ledger_id: uuid.UUID, body: S.PlanIn, principal: Writer, session: DbSession, sessions: CounterSessions, idempotency_key: idem.KeyHeader = None) -> Any:
    _limit(sessions, principal)

    def work() -> tuple[dict[str, Any], int]:
        actor = _actor(session, principal, ledger_id, lock=True)
        plan.apply_plan(session, actor, body)
        return plan.comparison(session, actor) | {"version": actor.ledger.version}, 200

    return _run(session, principal, idempotency_key, idem.Endpoint.LEDGER_PLAN, "PUT", {"ledger_id": ledger_id}, body, work)


@router.get("/ledgers/{ledger_id}/plan/comparison")
@limiter.limit(READ_LIMIT)
def plan_comparison(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    return plan.comparison(session, _actor(session, principal, ledger_id))


@router.get("/ledgers/{ledger_id}/changes")
def ledger_changes(ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession, sessions: CounterSessions, after_seq: int = Query(ge=0)) -> dict[str, Any]:
    abuse.enforce(sessions, [(CHANGES_MINUTE, _key(principal))])
    return service.changes(session, _actor(session, principal, ledger_id), after_seq)


@router.get("/ledgers/{ledger_id}/export.csv")
@limiter.limit("10/minute")
def export_csv(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> Response:
    from app.ledgers import reports

    actor = _actor(session, principal, ledger_id)
    body = reports.csv_export(session, actor)
    return Response(
        content=body.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="ledger-{ledger_id}.csv"'},
    )


@router.get("/ledgers/{ledger_id}/report")
@limiter.limit(READ_LIMIT)
def ledger_report(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    from app.ledgers import reports

    return reports.charts(session, _actor(session, principal, ledger_id))


@router.get("/ledgers/{ledger_id}/feedback")
@limiter.limit(READ_LIMIT)
def planner_feedback_state(request: Request, response: Response, ledger_id: uuid.UUID, principal: MemberPrincipal, session: DbSession) -> dict[str, Any]:
    from app.ledgers import reports

    return reports.feedback_state(session, _actor(session, principal, ledger_id))


@router.post("/ledgers/{ledger_id}/feedback")
def planner_feedback(ledger_id: uuid.UUID, body: S.FeedbackIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    from app.ledgers import reports

    _limit(sessions, principal)
    return _plain(session, lambda: reports.feedback(session, _actor(session, principal, ledger_id, lock=True), body))


@router.post("/ledgers/{ledger_id}/link-tour")
def link_tour(ledger_id: uuid.UUID, body: S.LinkTourIn, principal: Writer, session: DbSession, sessions: CounterSessions) -> Any:
    from app.ledgers import reports

    _limit(sessions, principal)
    return _plain(session, lambda: reports.link_tour(session, _actor(session, principal, ledger_id, lock=True), body))
