"""Cost Splitter fixes for GitHub issues #119 to #123, each test following the issue's own steps.

Runs against PostgreSQL. Uses the groups of tests/test_ledgers_api.py (owner, Nila and Mitu). The money pattern
of #119 is also checked by the shared vectors in ledger_examples.json, in Python and in TypeScript.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
import test_auth as support
import test_ledgers_api as L
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ledgers import engine
from app.models import OutboxEvent

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
group = L.group
pytestmark = pytest.mark.integration


def answer(g: L.Group, who: str, settlement: dict[str, Any], what: str) -> Any:
    return g.browsers[who].post(g.url(f"/settlements/{settlement['id']}/answer"), json={"answer": what, "expected_version": settlement["version"]})


def standalone(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> L.Group:
    return L.make_group("STANDALONE", client, postgres_session, fake)


def placeholder(g: L.Group, label: str = "Babu") -> str:
    added = g.browsers["owner"].post(g.url("/participants"), json={"label": label, "kind": "PLACEHOLDER"})
    assert added.status_code in (200, 201), added.text
    return next(p["id"] for p in g.summary()["participants"] if p["label"] == label)


# ---------------------------------------------------------------- #119 money with two-digit last group


@pytest.mark.parametrize("text", ["12,34", "5,50", "1,00", "1,2345", "12,34.50", "1,23,45"])
def test_119_a_two_digit_comma_group_is_refused(text: str) -> None:
    with pytest.raises(engine.InputError) as error:
        engine.parse_money(text)
    assert error.value.code == "INVALID_VALUE"


@pytest.mark.parametrize(("text", "paisa"), [("1,234", 123400), ("1,00,000", 10000000), ("1,23,456", 12345600), ("123,456.50", 12345650), ("0.29", 29)])
def test_119_thousands_and_lakh_commas_still_work(text: str, paisa: int) -> None:
    assert engine.parse_money(text) == paisa


def test_119_the_api_refuses_12_34(group: L.Group) -> None:
    body = {"client_id": str(uuid.uuid4()), "description": "Tea break", "amount": "12,34", "category": "food", **({"incurred_on": group.first_day} if group.first_day else {})}
    refused = group.browsers["owner"].post(group.url("/expenses"), json=body)
    assert refused.status_code == 422, refused.text
    problem = refused.json()["error"]["field_errors"][0]
    assert (problem["field"], problem["code"]) == ("amount", "INVALID_VALUE")
    assert L.add(group, amount="1,00,000")["amount_paisa"] == 10000000


# ---------------------------------------------------------------- #120 confirmed payment from a placeholder


def test_120_receiver_cancels_a_placeholder_payment_an_organiser_recorded(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    babu = placeholder(g)
    recorded = g.browsers["owner"].post(g.url("/settlements"), json={"from_participant_id": babu, "to_participant_id": g.pid["nila"], "amount": "100", "acknowledge_overpay": True})
    assert recorded.status_code == 201, recorded.text
    s = recorded.json()["settlement"]
    if s["state"] == "PENDING":
        confirmed = answer(g, "nila", s, "CONFIRM")
        assert confirmed.status_code == 200, confirmed.text
        s = confirmed.json()["settlement"]
    assert s["state"] == "CONFIRMED"
    assert answer(g, "owner", s, "VOID").status_code == 403  # the recorder is not a side of the payment
    before = g.balance("nila")
    cancelled = answer(g, "nila", s, "VOID")
    assert cancelled.status_code == 200 and cancelled.json()["settlement"]["state"] == "VOIDED", cancelled.text
    assert g.balance("nila") == before + 10000


def test_120_a_member_whose_account_is_gone_counts_as_no_account(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    s = g.browsers["owner"].post(g.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": g.pid["mitu"], "amount": "100", "acknowledge_overpay": True}).json()["settlement"]
    from app.ledgers.models import LedgerParticipant

    row = postgres_session.get(LedgerParticipant, uuid.UUID(g.pid["mitu"]))
    assert row is not None
    row.user_id = None  # what the account-deletion trigger does (B6)
    postgres_session.commit()
    gone = answer(g, "owner", s, "VOID")
    assert gone.status_code == 200 and gone.json()["settlement"]["state"] == "VOIDED", gone.text


def test_120_two_members_still_both_agree(group: L.Group) -> None:
    s = group.browsers["owner"].post(group.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": group.pid["nila"], "amount": "100", "acknowledge_overpay": True}).json()["settlement"]
    asked = answer(group, "owner", s, "VOID").json()["settlement"]
    assert asked["state"] == "CONFIRMED" and asked["void_requested_by"] == group.pid["owner"]


# ---------------------------------------------------------------- #121 reject on a closed ledger


def test_121_the_receiver_can_reject_a_pending_claim_after_closing(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    L.add(g)
    claim = g.browsers["nila"].post(g.url("/settlements"), json={"direction": "PAID", "counterparty_id": g.pid["owner"], "amount": "300"}).json()["settlement"]
    assert claim["state"] == "PENDING"
    assert g.browsers["owner"].post(g.url("/close"), json={"confirm_unsettled": True}).status_code == 200
    before = g.balance("nila")
    rejected = answer(g, "owner", claim, "REJECT")
    assert rejected.status_code == 200 and rejected.json()["settlement"]["state"] == "REJECTED", rejected.text
    assert g.balance("nila") == before and g.summary("owner")["you"]["pending_incoming_paisa"] == 0
    other = g.browsers["nila"].post(g.url("/settlements"), json={"direction": "PAID", "counterparty_id": g.pid["owner"], "amount": "100"})
    assert other.status_code == 409  # a closed ledger still takes no new "I paid" claim


# ---------------------------------------------------------------- #122 participants and their own inclusion


@pytest.mark.parametrize("change", [{"include_in_new": False}, {"default_weight": 1}, {"default_weight": 3}])
def test_122_a_participant_cannot_change_their_own_inclusion_or_weight(group: L.Group, change: dict[str, Any]) -> None:
    refused = group.browsers["nila"].patch(group.url(f"/participants/{group.pid['nila']}"), json=change)
    assert refused.status_code == 403, refused.text
    me = next(p for p in group.summary()["participants"] if p["id"] == group.pid["nila"])
    assert me["include_in_new"] is True and me["default_weight"] == 1
    expense = L.add(group)
    assert len(expense["split"]["shares"]) == 3  # Nila still shares the default split


def test_122_organisers_can_and_participants_can_still_leave(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    g.make_organiser("mitu")
    own = g.browsers["mitu"].patch(g.url(f"/participants/{g.pid['mitu']}"), json={"default_weight": 2})
    assert own.status_code == 200, own.text
    theirs = g.browsers["mitu"].patch(g.url(f"/participants/{g.pid['nila']}"), json={"include_in_new": False})
    assert theirs.status_code == 200, theirs.text
    left = g.browsers["nila"].patch(g.url(f"/participants/{g.pid['nila']}"), json={"remove": True})
    assert left.status_code == 200 and left.json()["left"] is True, left.text


# ---------------------------------------------------------------- #123 cancel requests


def _told(session: Session, settlement_outcome: str) -> list[list[str]]:
    session.expire_all()
    rows = session.scalars(select(OutboxEvent).where(OutboxEvent.topic == "ledger.settlement_answered").order_by(OutboxEvent.created_at))
    return [r.payload["user_ids"] for r in rows if r.payload.get("outcome") == settlement_outcome]


def test_123_only_the_other_side_is_asked_to_agree(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    g.make_organiser("mitu")
    L.add(g)
    made = g.browsers["mitu"].post(g.url("/settlements"), json={"from_participant_id": g.pid["nila"], "to_participant_id": g.pid["owner"], "amount": "100"})
    assert made.status_code == 201, made.text
    s = made.json()["settlement"]
    if s["state"] == "PENDING":
        s = answer(g, "owner", s, "CONFIRM").json()["settlement"]
    asked = answer(g, "owner", s, "VOID")
    assert asked.status_code == 200 and asked.json()["settlement"]["void_requested_by"] == g.pid["owner"]
    assert _told(postgres_session, "VOID_REQUESTED") == [[str(g.uid["nila"])]]  # not Mitu, who cannot agree
    assert answer(g, "mitu", asked.json()["settlement"], "VOID").status_code == 403


def test_123_the_asker_can_withdraw_and_the_other_side_can_decline(group: L.Group, postgres_session: Session) -> None:
    s = group.browsers["owner"].post(group.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": group.pid["nila"], "amount": "100", "acknowledge_overpay": True}).json()["settlement"]
    balance = group.balance("nila")

    asked = answer(group, "owner", s, "VOID").json()["settlement"]
    withdrawn = answer(group, "owner", asked, "KEEP")
    assert withdrawn.status_code == 200, withdrawn.text
    s = withdrawn.json()["settlement"]
    assert s["state"] == "CONFIRMED" and s["void_requested_by"] is None

    asked = answer(group, "owner", s, "VOID").json()["settlement"]  # asking again works after a withdrawal
    assert asked["void_requested_by"] == group.pid["owner"]
    assert answer(group, "mitu", asked, "KEEP").status_code == 403  # not a side of the payment
    declined = answer(group, "nila", asked, "KEEP")
    assert declined.status_code == 200 and declined.json()["settlement"]["void_requested_by"] is None, declined.text
    s = declined.json()["settlement"]
    assert s["state"] == "CONFIRMED" and group.balance("nila") == balance

    assert answer(group, "owner", s, "KEEP").json()["error"]["code"] == "INVALID_TRANSITION"  # no open request
    history = group.browsers["owner"].get(group.url("/settlements")).json()
    actions = [e["action"] for e in next(x for x in history["items"] if x["id"] == s["id"])["history"]]
    assert actions[-4:] == ["VOID_REQUESTED", "VOID_WITHDRAWN", "VOID_REQUESTED", "VOID_DECLINED"]
    assert _told(postgres_session, "VOID_WITHDRAWN") == [[str(group.uid["nila"])]]
    assert _told(postgres_session, "VOID_DECLINED") == [[str(group.uid["owner"])]]


def test_123_keep_is_refused_on_a_pending_payment(group: L.Group) -> None:
    L.add(group)
    claim = group.browsers["nila"].post(group.url("/settlements"), json={"direction": "PAID", "counterparty_id": group.pid["owner"], "amount": "100"}).json()["settlement"]
    assert answer(group, "owner", claim, "KEEP").json()["error"]["code"] == "INVALID_TRANSITION"


# ---------------------------------------------------------------- #185 receipt_object without an upload pipeline


@pytest.mark.parametrize("value", ["../not-a-real-object/anything.jpg", "receipts/real-looking.jpg"])
def test_185_an_expense_with_a_receipt_object_is_refused_and_nothing_is_stored(group: L.Group, value: str) -> None:
    body = {"client_id": str(uuid.uuid4()), "description": "Hotel", "amount": "4200", "category": "food", "receipt_object": value, **({"incurred_on": group.first_day} if group.first_day else {})}
    refused = group.browsers["owner"].post(group.url("/expenses"), json=body)
    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["field_errors"] == [{"field": "receipt_object", "code": "NOT_SUPPORTED"}]
    assert group.browsers["owner"].get(group.url("/expenses")).json()["items"] == []


def test_185_an_edit_cannot_add_a_receipt_object_but_null_is_still_fine(group: L.Group) -> None:
    expense = L.add(group)
    assert expense["has_receipt"] is False
    url = group.url(f"/expenses/{expense['id']}")
    refused = group.browsers["owner"].patch(url, json={"expected_version": expense["version"], "receipt_object": "other-user/receipt.jpg"})
    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["field_errors"][0]["code"] == "NOT_SUPPORTED"
    cleared = group.browsers["owner"].patch(url, json={"expected_version": expense["version"], "receipt_object": None})
    assert cleared.status_code == 200, cleared.text


# ---------------------------------------------------------------- #184 two participants with the same name


def shown_name(g: L.Group, who: str) -> str:
    return next(p["label"] for p in g.summary()["participants"] if p["id"] == g.pid[who])


def refused_as_duplicate(answer: Any, field: str) -> None:
    assert answer.status_code == 409, answer.text
    error = answer.json()["error"]
    assert error["code"] == "DUPLICATE_NAME"
    assert error["field_errors"] == [{"field": field, "code": "DUPLICATE_NAME"}]


def test_184_create_refuses_rafi_and_space_padded_rafi_and_writes_nothing(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    before = len(g.browsers["owner"].get("/api/v1/ledgers").json()["items"])
    made = g.browsers["owner"].post("/api/v1/ledgers", json={"title": "Bandarban trip", "placeholders": [{"label": "Rafi"}, {"label": "Tania"}, {"label": " rafi "}]})
    refused_as_duplicate(made, "placeholders[2].label")
    assert len(g.browsers["owner"].get("/api/v1/ledgers").json()["items"]) == before


def test_184_create_refuses_a_placeholder_with_the_owners_name(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    made = g.browsers["owner"].post("/api/v1/ledgers", json={"title": "Bandarban trip", "placeholders": [{"label": shown_name(g, "owner").upper()}]})
    refused_as_duplicate(made, "placeholders[0].label")


def test_184_adding_a_placeholder_with_a_members_or_placeholders_name_is_refused(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    add = lambda label: g.browsers["owner"].post(g.url("/participants"), json={"label": label, "kind": "PLACEHOLDER"})  # noqa: E731
    refused_as_duplicate(add(shown_name(g, "nila")), "label")  # the local probe's placeholder "Nila" beside member Nila
    assert add("Rafi").status_code in (200, 201)
    refused_as_duplicate(add("  RAFI  "), "label")
    assert add("Rafi Ahmed").status_code in (200, 201)  # a name that tells them apart is fine


def test_184_renaming_to_someone_elses_name_is_refused_but_a_new_spelling_of_ones_own_is_fine(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = standalone(client, postgres_session, fake)
    babu = placeholder(g, "Babu")
    placeholder(g, "Rafi")
    rename = lambda label: g.browsers["owner"].patch(g.url(f"/participants/{babu}"), json={"label": label})  # noqa: E731
    refused_as_duplicate(rename("rafi"), "label")
    refused_as_duplicate(rename(shown_name(g, "mitu")), "label")
    assert rename("BABU").status_code == 200
