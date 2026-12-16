"""The deprecated tour budget routes, served by the ledger service for one release (12.2, AM-7).

``POST /tours/{id}/expenses``, ``PATCH /tours/{id}/expenses/{eid}`` and ``POST /tours/{id}/settlements``
keep their old request shapes (user ids, ``amount_paisa`` or ``amount_bdt``, legacy categories) and are
translated into ledger requests on the tour's ledger, so the same validation, locking, history and
CS-03 rules apply. A legacy settlement is now ``PENDING`` until the receiver confirms. Before the tour is
confirmed every one of them answers ``409 MODULE_LOCKED`` (B11).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.ledgers import engine, policy, service, tour_link
from app.ledgers import schemas as S
from app.ledgers.models import Ledger, LedgerExpense, LedgerParticipant

CATEGORY = {"TRANSPORT": "intercity_transport", "STAY": "accommodation", "FOOD": "food", "ENTRY": "entry_fee", "OTHER": "other"}


def _actor(session: Session, user_id: uuid.UUID, tour_id: uuid.UUID, confirmed: bool) -> service.Actor:
    ledger = tour_link.ledger_for_tour(session, tour_id) if confirmed else None
    if ledger is None:
        raise ApiError("MODULE_LOCKED")
    return service.open_ledger(session, user_id, ledger.id, lock=True)


def _participant(session: Session, actor: service.Actor, user_id: Any, field: str) -> uuid.UUID:
    try:
        uid = uuid.UUID(str(user_id))
    except ValueError as error:
        raise service.invalid(field) from error
    pid = session.scalar(select(LedgerParticipant.id).where(LedgerParticipant.ledger_id == actor.ledger.id, LedgerParticipant.user_id == uid))
    if pid is None:
        raise service.invalid(field)
    return pid


def _amount(body: dict[str, Any]) -> str | None:
    if body.get("amount_paisa") is not None:
        value = body["amount_paisa"]
        if isinstance(value, bool) or not isinstance(value, int):
            raise service.invalid("amount_paisa")
        return engine.paisa_text(value)
    if body.get("amount_bdt") is not None:
        value = body["amount_bdt"]
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise service.invalid("amount_bdt", "TOO_PRECISE" if isinstance(value, float) else "INVALID_VALUE")  # floats are refused (B1)
        return str(value)
    return None


def _translate(session: Session, actor: service.Actor, body: dict[str, Any], *, editing: bool) -> dict[str, Any]:
    out: dict[str, Any] = {}
    amount = _amount(body)
    if amount is not None:
        out["amount"] = amount
    if body.get("description") is not None:
        out["description"] = str(body["description"])
    if body.get("category") is not None:
        out["category"] = CATEGORY.get(str(body["category"]), str(body["category"]))
    elif not editing:
        out["category"] = "other"
    if body.get("paid_by") is not None:
        payer = _participant(session, actor, body["paid_by"], "paid_by")
        out["payers"] = [{"participant_id": str(payer), "amount": amount}] if amount is not None else None
    if body.get("shares"):
        shares = dict(body["shares"])
        entries = []
        for user_id, share in shares.items():
            if isinstance(share, bool) or not isinstance(share, int):
                raise service.invalid("shares")
            entries.append({"participant_id": str(_participant(session, actor, user_id, "shares")), "value": engine.paisa_text(share)})
        out["split"] = {"method": "EXACT", "entries": entries}
    elif body.get("shared_by"):
        out["split"] = {"method": "EQUAL", "entries": [{"participant_id": str(_participant(session, actor, u, "shared_by"))} for u in body["shared_by"]]}
    if out.get("payers") is None:
        out.pop("payers", None)
    if not editing:
        out["incurred_on"] = _legacy_day(actor.ledger).isoformat()
    return out


def _legacy_day(ledger: Ledger) -> date:
    """The old API had no date: use today, moved into the window CS-B2 allows (ledger dates +- 7 days), so a client
    still on the deprecated route can add an expense before or after the trip."""
    today = policy.dhaka_today()
    if ledger.start_date is None or ledger.end_date is None:
        return today
    return min(max(today, ledger.start_date - policy.DATE_SLACK), ledger.end_date + policy.DATE_SLACK)


def _model(model: type[Any], data: dict[str, Any]) -> Any:
    try:
        return model.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        raise service.invalid(".".join(str(p) for p in first.get("loc", ())) or "body") from error


def add_expense(session: Session, user_id: uuid.UUID, tour_id: uuid.UUID, confirmed: bool, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
    actor = _actor(session, user_id, tour_id, confirmed)
    request = _model(S.ExpenseCreate, _translate(session, actor, body, editing=False))
    result, status = service.add_expense(session, actor, request)
    return {"ledger_id": str(actor.ledger.id), **result}, status


def edit_expense(session: Session, user_id: uuid.UUID, tour_id: uuid.UUID, confirmed: bool, expense_id: uuid.UUID, body: dict[str, Any]) -> dict[str, Any]:
    actor = _actor(session, user_id, tour_id, confirmed)
    data = _translate(session, actor, body, editing=True)
    expense = session.get(LedgerExpense, expense_id)
    data["expected_version"] = int(body["expected_version"]) if body.get("expected_version") is not None else (expense.version if expense else 0)
    if body.get("delete"):
        data = {"expected_version": data["expected_version"], "delete": True}
    request = _model(S.ExpenseEdit, data)
    return {"ledger_id": str(actor.ledger.id), **service.edit_expense(session, actor, expense_id, request)}


def settle(session: Session, user_id: uuid.UUID, tour_id: uuid.UUID, confirmed: bool, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
    actor = _actor(session, user_id, tour_id, confirmed)
    counterparty = _participant(session, actor, body.get("to_user"), "to_user")
    value = body.get("amount_paisa")
    if isinstance(value, bool) or not isinstance(value, int):
        raise service.invalid("amount_paisa")
    request = _model(S.SettlementCreate, {"direction": "PAID", "counterparty_id": str(counterparty), "amount": engine.paisa_text(value)})
    result, status = service.record_settlement(session, actor, request)
    return {"ledger_id": str(actor.ledger.id), **result}, status
