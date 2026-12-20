"""Cost Splitter API against real PostgreSQL (Features/Cost-Splitter-System-Design.md 18.9 to 18.11).

Every behaviour test runs for both ledger kinds (constraint 5): a standalone ledger whose members joined by
invitation, and the ledger a tour opens when it is confirmed. Same engine, same service, same answers.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import test_admin as admin
import test_auth as support
import test_tours as tours
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.ledgers import schemas as S
from app.ledgers import service
from app.ledgers.models import LedgerEvent, LedgerExpense, LedgerSettlementEvent
from app.planner.models import TripBrief

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration

KINDS = ("STANDALONE", "TOUR")
EMAILS = {"owner": "owner@example.com", "nila": "nila@example.com", "mitu": "mitu@example.com"}


@dataclass
class Group:
    kind: str
    ledger_id: str
    browsers: dict[str, TestClient]
    pid: dict[str, str]
    uid: dict[str, uuid.UUID]
    first_day: str | None = None  # expenses must fall within the ledger dates +- 7 days (CS-B2)
    tour_public_id: str | None = None
    tour_member: dict[str, str] | None = None

    def make_organiser(self, who: str) -> None:
        """14.2: only owners and organisers request corrections. A tour ledger follows the tour's roles."""
        if self.kind == "TOUR":
            assert self.tour_public_id and self.tour_member
            made = self.browsers["owner"].post(f"/api/v1/tours/{self.tour_public_id}/members/{self.tour_member[who]}/role", json={"role": "CO_ORGANIZER"})
        else:
            made = self.browsers["owner"].patch(self.url(f"/participants/{self.pid[who]}"), json={"role": "ORGANISER"})
        assert made.status_code == 200, made.text
        assert next(p for p in self.summary()["participants"] if p["id"] == self.pid[who])["role"] == "ORGANISER"

    def url(self, tail: str = "") -> str:
        return f"/api/v1/ledgers/{self.ledger_id}{tail}"

    def summary(self, who: str = "owner") -> dict[str, Any]:
        got = self.browsers[who].get(self.url())
        assert got.status_code == 200, got.text
        return got.json()

    def balance(self, who: str, viewer: str = "owner") -> int:
        return next(p["confirmed_balance_paisa"] for p in self.summary(viewer)["participants"] if p["id"] == self.pid[who])


def make_group(kind: str, template: TestClient, session: Session, auth: support.FakeGoTrue) -> Group:
    browsers = {name: tours.verified(template, session, auth, email, f"203.0.113.{60 + i}") for i, (name, email) in enumerate(EMAILS.items())}
    if kind == "TOUR":
        place = tours.destination(session)
        tour = tours.create_and_publish(browsers["owner"], place, minimum=3, maximum=5)
        tours.join_and_approve(browsers["owner"], browsers["nila"], tour["public_id"])
        tours.join_and_approve(browsers["owner"], browsers["mitu"], tour["public_id"])
        budget = browsers["owner"].get(f"/api/v1/tours/{tour['public_id']}/budget")
        assert budget.status_code == 200 and budget.json()["locked"] is False, budget.text
        ledger_id = budget.json()["ledger_id"]
    else:
        created = browsers["owner"].post("/api/v1/ledgers", json={"title": "Sylhet weekend"})
        assert created.status_code == 201, created.text
        assert created.headers["Location"].endswith(created.json()["ledger"]["id"])
        ledger_id = created.json()["ledger"]["id"]
        invite = browsers["owner"].post(f"/api/v1/ledgers/{ledger_id}/invitations", json={"kind": "LINK", "max_uses": 5})
        assert invite.status_code == 201, invite.text
        for name in ("nila", "mitu"):
            joined = browsers[name].post("/api/v1/ledger-invitations/accept", json={"token": invite.json()["token"]})
            assert joined.status_code == 200, joined.text
    pid = {}
    for name, browser in browsers.items():
        got = browser.get(f"/api/v1/ledgers/{ledger_id}")
        assert got.status_code == 200, got.text
        assert got.headers["Cache-Control"].startswith("no-store")
        pid[name] = got.json()["you"]["participant_id"]
    uid = {name: uuid.UUID(str(auth.users[email]["id"])) for name, email in EMAILS.items()}
    group = Group(kind, ledger_id, browsers, pid, uid)
    group.first_day = group.summary()["ledger"]["start_date"]
    if kind == "TOUR":
        from app.tours.models import TourMember

        group.tour_public_id = tour["public_id"]
        group.tour_member = {name: str(session.scalar(select(TourMember.id).where(TourMember.user_id == uid[name], TourMember.state == "ACTIVE"))) for name in EMAILS}
    return group


@pytest.fixture(params=KINDS)
def group(request: pytest.FixtureRequest, client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> Group:
    return make_group(request.param, client, postgres_session, fake)


def add(g: Group, who: str = "owner", amount: str = "900", **extra: Any) -> dict[str, Any]:
    body = {"client_id": str(uuid.uuid4()), "description": "Dinner at Panshi", "amount": amount, "category": "food", **({"incurred_on": g.first_day} if g.first_day else {}), **extra}
    made = g.browsers[who].post(g.url("/expenses"), json=body)
    assert made.status_code == 201, made.text
    return made.json()["expense"]


# ---------------------------------------------------------------- balances and settlements (N, Z08)


def test_cst_n04_n05_pending_never_counts_until_the_receiver_confirms(group: Group) -> None:
    expense = add(group, amount="৯০০")  # Bangla digits, owner pays, EQUAL across three
    assert expense["amount_paisa"] == 90000 and sum(s["share_paisa"] for s in expense["split"]["shares"]) == 90000
    assert sum(p["confirmed_balance_paisa"] for p in group.summary()["participants"]) == 0
    assert group.balance("nila") == -30000

    paid = group.browsers["nila"].post(group.url("/settlements"), json={"client_id": str(uuid.uuid4()), "direction": "PAID", "counterparty_id": group.pid["owner"], "amount": "300", "method_label": "BKASH"})
    assert paid.status_code == 201, paid.text
    settlement = paid.json()["settlement"]
    assert settlement["state"] == "PENDING"
    mine = group.summary("nila")["you"]
    assert mine["confirmed_balance_paisa"] == -30000 and mine["pending_outgoing_paisa"] == 30000  # CST-N04
    waiting = [t for t in group.summary("nila")["transfers"] if t["from"] == group.pid["nila"]]
    assert waiting and waiting[0]["waiting_paisa"] == 30000

    stranger = group.browsers["mitu"].post(group.url(f"/settlements/{settlement['id']}/answer"), json={"answer": "CONFIRM", "expected_version": 1})
    assert stranger.status_code == 403  # CST-Z08
    confirmed = group.browsers["owner"].post(group.url(f"/settlements/{settlement['id']}/answer"), json={"answer": "CONFIRM", "expected_version": 1})
    assert confirmed.status_code == 200 and confirmed.json()["settlement"]["state"] == "CONFIRMED", confirmed.text
    assert group.balance("nila") == 0  # CST-N05

    one_side = group.browsers["nila"].post(group.url(f"/settlements/{settlement['id']}/answer"), json={"answer": "VOID", "expected_version": 2})
    assert one_side.status_code == 200 and one_side.json()["settlement"]["state"] == "CONFIRMED"  # one side never undoes it
    history = group.browsers["owner"].get(group.url("/settlements")).json()
    actions = [e["action"] for e in next(s for s in history["items"] if s["id"] == settlement["id"])["history"]]
    assert actions == ["RECORDED", "CONFIRMED", "VOID_REQUESTED"]


def test_cancelling_a_confirmed_payment(group: Group, postgres_session: Session) -> None:
    """13.8: both people agree; a payment the receiver recorded for someone without an account needs only the receiver."""
    owner, nila = group.browsers["owner"], group.browsers["nila"]
    paid = owner.post(group.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": group.pid["nila"], "amount": "100", "acknowledge_overpay": True}).json()["settlement"]
    before = group.balance("owner")
    asked = owner.post(group.url(f"/settlements/{paid['id']}/answer"), json={"answer": "VOID", "expected_version": paid["version"]}).json()["settlement"]
    assert asked["state"] == "CONFIRMED" and asked["void_requested_by"] == group.pid["owner"] and group.balance("owner") == before
    agreed = nila.post(group.url(f"/settlements/{paid['id']}/answer"), json={"answer": "VOID", "expected_version": asked["version"]})
    assert agreed.status_code == 200 and agreed.json()["settlement"]["state"] == "VOIDED" and group.balance("owner") == before + 10000

    if group.kind == "STANDALONE":
        added = owner.post(group.url("/participants"), json={"label": "Babu", "kind": "PLACEHOLDER"})
        assert added.status_code in (200, 201), added.text
        babu = next(p["id"] for p in group.summary()["participants"] if p["label"] == "Babu")
        cash = owner.post(group.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": babu, "amount": "225", "acknowledge_overpay": True}).json()["settlement"]
        alone = owner.post(group.url(f"/settlements/{cash['id']}/answer"), json={"answer": "VOID", "expected_version": cash["version"]})
        assert alone.status_code == 200 and alone.json()["settlement"]["state"] == "VOIDED", alone.text

        # Issue #120: an organiser records Babu -> Nila and Nila confirms; Nila can still cancel it alone.
        recorded = owner.post(group.url("/settlements"), json={"from_participant_id": babu, "to_participant_id": group.pid["nila"], "amount": "100", "acknowledge_overpay": True})
        assert recorded.status_code == 201, recorded.text
        by_owner = recorded.json()["settlement"]
        confirmed = nila.post(group.url(f"/settlements/{by_owner['id']}/answer"), json={"answer": "CONFIRM", "expected_version": by_owner["version"]}).json()["settlement"]
        assert confirmed["state"] == "CONFIRMED"
        cancelled = nila.post(group.url(f"/settlements/{by_owner['id']}/answer"), json={"answer": "VOID", "expected_version": confirmed["version"]})
        assert cancelled.status_code == 200 and cancelled.json()["settlement"]["state"] == "VOIDED", cancelled.text


def test_cst_n08_overpay_needs_acknowledgement(group: Group) -> None:
    add(group)
    body = {"direction": "PAID", "counterparty_id": group.pid["owner"], "amount": "500"}
    refused = group.browsers["nila"].post(group.url("/settlements"), json=body)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "OVERPAY_NOT_ACKNOWLEDGED"
    assert refused.json()["error"]["details"] == {"owed_paisa": 30000}
    accepted = group.browsers["nila"].post(group.url("/settlements"), json={**body, "acknowledge_overpay": True})
    assert accepted.status_code == 201, accepted.text


def test_settlement_note_never_holds_an_account_number(group: Group) -> None:
    add(group)
    refused = group.browsers["nila"].post(group.url("/settlements"), json={"direction": "PAID", "counterparty_id": group.pid["owner"], "amount": "100", "note": "sent to 01711000000"})
    assert refused.status_code == 422
    assert refused.json()["error"]["field_errors"][0]["code"] == "LOOKS_LIKE_ACCOUNT_NUMBER"


def test_received_is_the_receivers_own_confirmation(group: Group) -> None:
    add(group)
    got = group.browsers["owner"].post(group.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": group.pid["mitu"], "amount": "300", "method_label": "CASH"})
    assert got.status_code == 201 and got.json()["settlement"]["state"] == "CONFIRMED", got.text
    assert group.balance("mitu") == 0


# ---------------------------------------------------------------- authorisation and corrections (Z)


def test_cst_z01_outsider_and_z14_staff_get_404(group: Group, client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    outsider = tours.verified(client, postgres_session, fake, "outsider@example.com", "203.0.113.90")
    assert outsider.get(group.url()).status_code == 404
    assert outsider.get(group.url("/expenses")).status_code == 404
    staff = admin.staff_client(client, postgres_session, fake, "staff@example.com", "superadmin", "203.0.113.91")
    assert staff.get(group.url()).status_code == 404


def test_cst_z02_to_z05_only_the_author_edits_and_corrections_need_approval(group: Group) -> None:
    group.make_organiser("nila")
    expense = add(group)
    edit = group.browsers["nila"].patch(group.url(f"/expenses/{expense['id']}"), json={"expected_version": 1, "amount": "600"})
    assert edit.status_code == 403 and edit.json()["error"]["code"] == "NOT_AUTHOR"  # CST-Z02, also for organisers

    short = group.browsers["nila"].post(group.url(f"/expenses/{expense['id']}/corrections"), json={"base_version": 1, "justification": "wrong", "changes": {"amount": "600"}})
    assert short.status_code == 422 and short.json()["error"]["field_errors"][0]["code"] == "TOO_SHORT", short.text  # CST-Z03

    filed = group.browsers["nila"].post(group.url(f"/expenses/{expense['id']}/corrections"), json={"base_version": 1, "justification": "The receipt says 600 taka, not 900.", "changes": {"amount": "600"}})
    assert filed.status_code == 201, filed.text
    correction = filed.json()["correction"]
    assert correction["state"] == "PENDING" and correction["approval_rule"] == "AUTHOR"

    own = group.browsers["nila"].post(group.url(f"/corrections/{correction['id']}/answer"), json={"decision": "APPROVE"})
    assert own.status_code == 403  # CST-Z04
    approved = group.browsers["owner"].post(group.url(f"/corrections/{correction['id']}/answer"), json={"decision": "APPROVE", "reason": "Checked the receipt."})
    assert approved.status_code == 200 and approved.json()["correction"]["state"] == "APPROVED", approved.text

    detail = group.browsers["mitu"].get(group.url(f"/expenses/{expense['id']}")).json()
    assert detail["expense"]["amount_paisa"] == 60000 and detail["expense"]["version"] == 2
    last = detail["revisions"][-1]
    assert last["action"] == "CORRECTED" and last["correction_id"] == correction["id"]  # CST-Z05
    assert group.balance("nila") == -20000


def test_cst_z06_correction_is_superseded_by_a_later_author_edit(group: Group) -> None:
    group.make_organiser("nila")
    expense = add(group)
    filed = group.browsers["nila"].post(group.url(f"/expenses/{expense['id']}/corrections"), json={"base_version": 1, "justification": "The receipt says 600 taka, not 900.", "changes": {"amount": "600"}})
    assert filed.status_code == 201, filed.text
    edited = group.browsers["owner"].patch(group.url(f"/expenses/{expense['id']}"), json={"expected_version": 1, "description": "Dinner and tea"})
    assert edited.status_code == 200, edited.text
    late = group.browsers["owner"].post(group.url(f"/corrections/{filed.json()['correction']['id']}/answer"), json={"decision": "APPROVE"})
    assert late.status_code == 409 and late.json()["error"]["code"] == "CORRECTION_SUPERSEDED"
    assert group.browsers["owner"].get(group.url(f"/expenses/{expense['id']}")).json()["expense"]["amount_paisa"] == 90000


def test_stale_author_edit_names_the_current_version(group: Group) -> None:
    expense = add(group)
    first = group.browsers["owner"].patch(group.url(f"/expenses/{expense['id']}"), json={"expected_version": 1, "note": "first"})
    assert first.status_code == 200, first.text
    second = group.browsers["owner"].patch(group.url(f"/expenses/{expense['id']}"), json={"expected_version": 1, "note": "second"})
    assert second.status_code == 409 and second.json()["error"]["code"] == "STALE_VERSION"
    assert second.json()["error"]["details"] == {"current": 2}


def test_cst_z15_writes_need_the_csrf_token(group: Group) -> None:
    browser = group.browsers["owner"]
    token = browser.headers.pop("X-CSRF-Token")
    try:
        refused = browser.post(group.url("/expenses"), json={"description": "Tea", "amount": "30", "category": "food"})
        assert refused.status_code == 403 and refused.json()["error"]["code"] == "CSRF_INVALID"
    finally:
        browser.headers["X-CSRF-Token"] = token


def test_unknown_fields_and_float_amounts_are_refused(group: Group) -> None:
    extra = group.browsers["owner"].post(group.url("/expenses"), json={"description": "Tea", "amount": "30", "category": "food", "paid": True})
    assert extra.status_code == 422
    floated = group.browsers["owner"].post(group.url("/expenses"), json={"description": "Tea", "amount": 30.5, "category": "food"})
    assert floated.status_code == 422


def test_cst_z13_another_members_brief_is_404(group: Group, postgres_session: Session) -> None:
    from app.models import Destination, DestinationStatus

    place = Destination(status=DestinationStatus.PUBLISHED, name_bn="সিলেট", name_en="Sylhet")
    postgres_session.add(place)
    postgres_session.flush()
    brief = TripBrief(owner_user_id=group.uid["nila"], destination_id=place.id, title="Nila's plan", inputs={}, estimate={}, rules_version="planner-rules-1.0.0", catalogue_version="x")
    postgres_session.add(brief)
    postgres_session.commit()
    version = group.summary()["ledger"]["version"]
    got = group.browsers["owner"].put(group.url("/plan"), json={"expected_version": version, "source": "TRIP_BRIEF", "brief_id": str(brief.id)})
    assert got.status_code == 404


def test_manual_plan_and_comparison(group: Group) -> None:
    add(group, amount="9000")
    if group.kind == "STANDALONE":
        version = group.summary()["ledger"]["version"]
        dated = group.browsers["owner"].patch(group.url(), json={"expected_version": version, "start_date": (datetime.now(UTC).date()).isoformat(), "end_date": (datetime.now(UTC).date() + timedelta(days=2)).isoformat()})
        assert dated.status_code == 200, dated.text
    version = group.summary()["ledger"]["version"]
    plan = group.browsers["owner"].put(group.url("/plan"), json={"expected_version": version, "source": "MANUAL", "basis": "PER_PERSON_PER_TRIP", "min": "2500", "max": "4000"})
    assert plan.status_code == 200, plan.text
    comparison = group.browsers["mitu"].get(group.url("/plan/comparison")).json()
    assert comparison["normalised"]["group_total"]["low"] == "7500.00"
    assert comparison["status"] == "within_range"


# ---------------------------------------------------------------- invitations (Z10 to Z12)


def test_cst_z10_z11_invitations(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    owner = tours.verified(client, postgres_session, fake, "owner@example.com", "203.0.113.70")
    member = tours.verified(client, postgres_session, fake, "mitu@example.com", "203.0.113.71")
    created = owner.post("/api/v1/ledgers", json={"title": "Bandarban trek", "placeholders": [{"label": "Mitu"}]})
    assert created.status_code == 201, created.text
    ledger = created.json()["ledger"]["id"]
    placeholder = next(p["id"] for p in created.json()["participants"] if p["kind"] == "PLACEHOLDER")
    paid = owner.post(f"/api/v1/ledgers/{ledger}/expenses", json={"description": "Jeep hire", "amount": "1000", "category": "local_transport"})
    assert paid.status_code == 201, paid.text

    personal = owner.post(f"/api/v1/ledgers/{ledger}/invitations", json={"kind": "PERSONAL", "placeholder_participant_id": placeholder})
    assert personal.status_code == 201, personal.text
    token = personal.json()["token"]
    preview = member.post("/api/v1/ledger-invitations/preview", json={"token": token})
    assert preview.status_code == 200 and preview.json()["placeholder_label"] == "Mitu"
    joined = member.post("/api/v1/ledger-invitations/accept", json={"token": token})
    assert joined.status_code == 200 and joined.json()["claimed_placeholder"] is True, joined.text
    assert joined.json()["participant_id"] == placeholder  # CST-Z11: earlier lines keep their ids
    assert joined.json()["summary"]["you"]["confirmed_balance_paisa"] == -50000

    link = owner.post(f"/api/v1/ledgers/{ledger}/invitations", json={"kind": "LINK"}).json()
    revoked = owner.patch(f"/api/v1/ledgers/{ledger}/invitations/{link['invitation_id']}", json={"revoke": True})
    assert revoked.status_code == 200, revoked.text
    stranger = tours.verified(client, postgres_session, fake, "late@example.com", "203.0.113.72")
    for bad in (token, link["token"], "x" * 43):  # used, revoked, unknown: one answer (CST-Z10)
        refused = stranger.post("/api/v1/ledger-invitations/accept", json={"token": bad})
        assert refused.status_code == 404 and refused.json()["error"]["code"] == "INVITATION_INVALID"


def test_cst_z12_tour_ledgers_use_tour_membership(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = make_group("TOUR", client, postgres_session, fake)
    refused = g.browsers["owner"].post(g.url("/invitations"), json={"kind": "LINK"})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "TOUR_LEDGER_USES_TOUR_MEMBERSHIP"
    assert g.summary()["ledger"]["kind"] == "TOUR"


def test_standalone_close_with_debts_needs_confirmation(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = make_group("STANDALONE", client, postgres_session, fake)
    add(g)
    refused = g.browsers["owner"].post(g.url("/close"), json={"confirm_unsettled": False})
    assert refused.status_code == 409 and refused.json()["error"]["details"]["remaining"]
    closed = g.browsers["owner"].post(g.url("/close"), json={"confirm_unsettled": True})
    assert closed.status_code == 200, closed.text
    locked = g.browsers["nila"].post(g.url("/expenses"), json={"description": "Tea", "amount": "30", "category": "food"})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "LEDGER_CLOSED"
    received = g.browsers["owner"].post(g.url("/settlements"), json={"direction": "RECEIVED", "counterparty_id": g.pid["nila"], "amount": "300"})
    assert received.status_code == 201, received.text  # a closed ledger still records money received


# ---------------------------------------------------------------- offline safety (X02, X03), sync and export


def test_cst_x02_x03_retries_never_duplicate(group: Group, postgres_session: Session) -> None:
    body = {"client_id": str(uuid.uuid4()), "description": "Boat", "amount": "1200.50", "category": "local_transport", **({"incurred_on": group.first_day} if group.first_day else {})}
    key = str(uuid.uuid4())
    first = group.browsers["owner"].post(group.url("/expenses"), json=body, headers={"Idempotency-Key": key})
    replay = group.browsers["owner"].post(group.url("/expenses"), json=body, headers={"Idempotency-Key": key})
    assert first.status_code == replay.status_code == 201 and replay.headers["Idempotent-Replayed"] == "true"
    later = group.browsers["owner"].post(group.url("/expenses"), json=body, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert later.status_code == 200 and later.json()["duplicate_recovered"] is True  # CST-X03: past the key window
    assert later.json()["expense"]["id"] == first.json()["expense"]["id"]
    clash = group.browsers["owner"].post(group.url("/expenses"), json={**body, "amount": "99"})
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "DUPLICATE_CLIENT_ID"
    count = postgres_session.scalar(select(func.count()).select_from(LedgerExpense).where(LedgerExpense.ledger_id == uuid.UUID(group.ledger_id)))
    assert count == 1


def test_rotation_lets_a_client_preview_the_extra_paisa(group: Group) -> None:
    """The form must be able to show who gets the extra paisa: deleted expenses count, and an edit keeps its own rotation."""
    from app.ledgers import engine

    def expected(amount: int, rotation: int) -> dict[str, int]:
        people = group.summary()["participants"]
        entries = [{"participant_id": p["id"]} for p in people]
        return engine.split(amount, "EQUAL", entries, {p["id"]: p["position"] for p in people}, rotation).shares

    first = add(group, amount="100")
    assert group.browsers["owner"].patch(group.url(f"/expenses/{first['id']}"), json={"expected_version": 1, "delete": True}).status_code == 200
    rotation = group.summary()["totals"]["next_rotation"]
    assert rotation == 1 and group.summary()["totals"]["expense_count"] == 0
    second = add(group, amount="100")
    assert second["split"]["rotation"] == rotation
    assert {s["participant_id"]: s["share_paisa"] for s in second["split"]["shares"]} == expected(10000, rotation)
    add(group, amount="50")
    edited = group.browsers["owner"].patch(group.url(f"/expenses/{second['id']}"), json={"expected_version": 1, "amount": "200"})
    assert edited.status_code == 200, edited.text
    assert {s["participant_id"]: s["share_paisa"] for s in edited.json()["expense"]["split"]["shares"]} == expected(20000, rotation)


def test_changes_feed_and_csv_reconcile(group: Group) -> None:
    start = group.summary()["ledger"]["seq"]
    expense = add(group, amount="1000")
    feed = group.browsers["nila"].get(group.url(f"/changes?after_seq={start}")).json()
    assert feed["full_resync"] is False and [e["id"] for e in feed["expenses"]] == [expense["id"]]
    assert feed["seq"] > start
    csv = group.browsers["nila"].get(group.url("/export.csv"))
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    assert csv.headers["Cache-Control"].startswith("no-store")
    assert "Dinner at Panshi" in csv.text


def test_participant_balance_equation(group: Group) -> None:
    add(group, amount="900")
    got = group.browsers["nila"].get(group.url(f"/participants/{group.pid['owner']}/balance"))
    assert got.status_code == 200, got.text
    eq = got.json()["equation"]
    assert eq["paid_paisa"] - eq["share_paisa"] + eq["sent_paisa"] - eq["received_paisa"] == eq["net_paisa"] == 60000


# ---------------------------------------------------------------- concurrency (K), service level with real sessions


def _threads(count: int, work: Any) -> list[Any]:
    results: list[Any] = [None] * count
    gate = threading.Barrier(count)

    def run(i: int) -> None:
        gate.wait()
        try:
            results[i] = work(i)
        except Exception as error:  # noqa: BLE001  # the outcome is what the test checks
            results[i] = error

    threads = [threading.Thread(target=run, args=(i,)) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return results


def test_cst_k01_parallel_creates_keep_seq_and_balances(group: Group, postgres_session: Session) -> None:
    factory = sessionmaker(bind=postgres_session.get_bind(), expire_on_commit=False)
    ledger_id = uuid.UUID(group.ledger_id)

    def create(i: int) -> int:
        with factory() as session:
            actor = service.open_ledger(session, group.uid["owner"], ledger_id, lock=True)
            body = S.ExpenseCreate(client_id=uuid.uuid4(), description=f"Snack {i:02d}", amount=f"{10 + i}", category="food", incurred_on=group.first_day)
            _, status = service.add_expense(session, actor, body)
            session.commit()
            return status

    results = _threads(20, create)
    assert results == [201] * 20, results
    postgres_session.expire_all()
    seqs = list(postgres_session.scalars(select(LedgerEvent.seq).where(LedgerEvent.ledger_id == ledger_id).order_by(LedgerEvent.seq)))
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))  # strictly increasing, no gaps or twins
    assert sum(p["confirmed_balance_paisa"] for p in group.summary()["participants"]) == 0


def test_cst_k02_parallel_edits_one_wins(group: Group, postgres_session: Session) -> None:
    expense = add(group)
    factory = sessionmaker(bind=postgres_session.get_bind(), expire_on_commit=False)

    def edit(i: int) -> str:
        with factory() as session:
            try:
                actor = service.open_ledger(session, group.uid["owner"], uuid.UUID(group.ledger_id), lock=True)
                service.edit_expense(session, actor, uuid.UUID(expense["id"]), S.ExpenseEdit(expected_version=1, note=f"edit {i}"))
                session.commit()
                return "ok"
            except Exception as error:  # noqa: BLE001
                session.rollback()
                return getattr(error, "code", repr(error))

    assert sorted(_threads(2, edit)) == ["STALE_VERSION", "ok"]


def test_cst_k05_confirm_and_void_race_has_one_outcome(group: Group, postgres_session: Session) -> None:
    add(group)
    recorded = group.browsers["nila"].post(group.url("/settlements"), json={"direction": "PAID", "counterparty_id": group.pid["owner"], "amount": "300"})
    settlement_id = uuid.UUID(recorded.json()["settlement"]["id"])
    factory = sessionmaker(bind=postgres_session.get_bind(), expire_on_commit=False)
    moves = [("owner", "CONFIRM"), ("nila", "VOID")]

    def answer(i: int) -> str:
        who, what = moves[i]
        with factory() as session:
            try:
                actor = service.open_ledger(session, group.uid[who], uuid.UUID(group.ledger_id), lock=True)
                service.answer_settlement(session, actor, settlement_id, S.SettlementAnswer(answer=what, expected_version=1))  # type: ignore[arg-type]
                session.commit()
                return "ok"
            except Exception as error:  # noqa: BLE001
                session.rollback()
                return getattr(error, "code", repr(error))

    outcomes = _threads(2, answer)
    assert sorted(outcomes) in (["STALE_VERSION", "ok"], ["INVALID_TRANSITION", "ok"]), outcomes
    postgres_session.expire_all()
    actions = list(postgres_session.scalars(select(LedgerSettlementEvent.action).where(LedgerSettlementEvent.settlement_id == settlement_id).order_by(LedgerSettlementEvent.created_at)))
    assert actions[0] == "RECORDED" and len(actions) == 2 and actions[1] in ("CONFIRMED", "VOIDED")


# ---------------------------------------------------------------- migration 0026 (M01 to M03)

BACKEND = Path(__file__).resolve().parents[1]


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DATABASE_URL": url, "MIGRATION_DATABASE_URL": url, "APP_ENV": "test"}
    return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True, check=False)


@pytest.fixture()
def legacy_database() -> Any:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    if not url.rsplit("/", 1)[-1].split("?")[0].endswith("_test"):
        pytest.fail("Refusing to reset a database whose name does not end with '_test'")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    done = _alembic(url, "upgrade", "0025_planner_catalogue")
    assert done.returncode == 0, done.stderr[-2000:]
    try:
        yield url, engine
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
        engine.dispose()


def _seed_tour(conn: Any, *, corrupt: bool = False) -> dict[str, uuid.UUID]:
    ids = {name: uuid.uuid4() for name in ("rafi", "nila", "mitu", "tour", "e1", "e2", "s1")}
    for name in ("rafi", "nila", "mitu"):
        conn.execute(text("INSERT INTO users (id, email, display_name, is_team_account, created_at) VALUES (:i, :e, :d, false, now())"), {"i": ids[name], "e": f"{name}@example.com", "d": name.title() + " Ahmed"})
    start = datetime.now(UTC).date() + timedelta(days=10)
    conn.execute(
        text(
            "INSERT INTO tours (id, public_id, creator_id, title, policy, start_date, end_date, recruit_deadline, lifecycle, recruitment, "
            "recruitment_choice, min_members, max_members, seats_taken, confirmed_at, version, created_at, updated_at) "
            "VALUES (:i, 'TMIGRATE01', :c, 'Sajek weekend explorers', 'OPEN', :s, :e, :d, 'CONFIRMED', 'OPEN', 'OPEN', 2, 5, 3, now(), 1, now(), now())"
        ),
        {"i": ids["tour"], "c": ids["rafi"], "s": start, "e": start + timedelta(days=2), "d": datetime.now(UTC) + timedelta(days=2)},
    )
    for name, role, state in (("rafi", "CREATOR", "ACTIVE"), ("nila", "TOURMATE", "ACTIVE"), ("mitu", "TOURMATE", "LEFT")):
        conn.execute(
            text("INSERT INTO tour_members (id, tour_id, user_id, role, state, seats, joined_via, joined_at, ended_at) VALUES (gen_random_uuid(), :t, :u, :r, CAST(:s AS text), 1, 'REQUEST', now(), CASE WHEN CAST(:s AS text) = 'LEFT' THEN now() END)"),
            {"t": ids["tour"], "u": ids[name], "r": role, "s": state},
        )
    if corrupt:
        conn.execute(text("SET session_replication_role = replica"))  # lets the fixture break the 0024 sum rule
    for expense, payer, amount, shares in (("e1", "rafi", 90000, {"rafi": 30000, "nila": 30000, "mitu": 30000}), ("e2", "nila", 1001, {"rafi": 334, "nila": 334, "mitu": 333})):
        conn.execute(
            text("INSERT INTO expenses (id, tour_id, author_id, paid_by, amount_paisa, category, description, settled, version, created_at, updated_at) VALUES (:i, :t, :a, :a, :m, 'FOOD', 'Dinner', false, 1, now(), now())"),
            {"i": ids[expense], "t": ids["tour"], "a": ids[payer], "m": amount},
        )
        for who, share in shares.items():
            conn.execute(text("INSERT INTO expense_shares (expense_id, user_id, share_paisa) VALUES (:e, :u, :s)"), {"e": ids[expense], "u": ids[who], "s": share - (1 if corrupt and who == "mitu" else 0)})
        conn.execute(text("""INSERT INTO expense_history (id, expense_id, actor_id, "before", "after", created_at) VALUES (gen_random_uuid(), :e, :a, '{}'::jsonb, '{"amount_paisa": 1}'::jsonb, now())"""), {"e": ids[expense], "a": ids[payer]})
    conn.execute(text("INSERT INTO settlements (id, tour_id, from_user, to_user, amount_paisa, marked_by, created_at) VALUES (:i, :t, :f, :r, 20000, :f, now())"), {"i": ids["s1"], "t": ids["tour"], "f": ids["mitu"], "r": ids["rafi"]})
    if corrupt:
        conn.execute(text("SET session_replication_role = origin"))
    return ids


def _old_net(conn: Any, tour: uuid.UUID) -> dict[uuid.UUID, int]:
    rows = conn.execute(
        text(
            """
            SELECT u, sum(v) FROM (
              SELECT paid_by u, amount_paisa v FROM expenses WHERE tour_id = :t AND deleted_at IS NULL
              UNION ALL SELECT s.user_id, -s.share_paisa FROM expense_shares s JOIN expenses e ON e.id = s.expense_id WHERE e.tour_id = :t AND e.deleted_at IS NULL
              UNION ALL SELECT from_user, amount_paisa FROM settlements WHERE tour_id = :t
              UNION ALL SELECT to_user, -amount_paisa FROM settlements WHERE tour_id = :t
            ) x GROUP BY u
            """
        ),
        {"t": tour},
    ).all()
    return {row[0]: int(row[1]) for row in rows}


def test_cst_m01_m02_migration_keeps_every_balance(legacy_database: Any) -> None:
    url, engine = legacy_database
    with engine.begin() as conn:
        ids = _seed_tour(conn)
    with engine.connect() as conn:
        before = _old_net(conn, ids["tour"])
    done = _alembic(url, "upgrade", "head")
    assert done.returncode == 0, done.stderr[-3000:]
    with engine.connect() as conn:
        ledger = conn.execute(text("SELECT id, kind, seq FROM ledgers WHERE tour_id = :t"), {"t": ids["tour"]}).one()
        assert ledger.kind == "TOUR" and ledger.seq == 1
        people = {row.user_id: row for row in conn.execute(text("SELECT id, user_id, left_at, role FROM ledger_participants WHERE ledger_id = :l"), {"l": ledger.id})}
        after = dict(
            conn.execute(
                text(
                    """
                    SELECT p.user_id, COALESCE(paid, 0) - COALESCE(share, 0) + COALESCE(sent, 0) - COALESCE(got, 0)
                    FROM ledger_participants p
                    LEFT JOIN (SELECT participant_id, sum(amount_paisa) paid FROM ledger_expense_payers GROUP BY 1) a ON a.participant_id = p.id
                    LEFT JOIN (SELECT participant_id, sum(share_paisa) share FROM ledger_expense_shares GROUP BY 1) b ON b.participant_id = p.id
                    LEFT JOIN (SELECT from_participant_id, sum(amount_paisa) sent FROM ledger_settlements WHERE state = 'CONFIRMED' GROUP BY 1) c ON c.from_participant_id = p.id
                    LEFT JOIN (SELECT to_participant_id, sum(amount_paisa) got FROM ledger_settlements WHERE state = 'CONFIRMED' GROUP BY 1) d ON d.to_participant_id = p.id
                    WHERE p.ledger_id = :l
                    """
                ),
                {"l": ledger.id},
            ).all()
        )
        assert {u: int(v) for u, v in after.items()} == before  # CST-M01
        assert conn.scalar(text("SELECT count(*) FROM ledger_expense_revisions WHERE migrated")) == 2
        events = conn.execute(text("SELECT action FROM ledger_settlement_events WHERE settlement_id = :s ORDER BY action DESC"), {"s": ids["s1"]}).scalars().all()
        assert events == ["RECORDED", "CONFIRMED"]
        assert conn.scalar(text("SELECT state FROM ledger_settlements WHERE id = :s"), {"s": ids["s1"]}) == "CONFIRMED"
        assert people[ids["mitu"]].left_at is not None and people[ids["rafi"]].role == "OWNER"  # CST-M02
        assert conn.scalar(text("SELECT split_method FROM ledger_expenses WHERE id = :e"), {"e": ids["e2"]}) == "EQUAL"
    with engine.connect() as conn, pytest.raises(Exception, match="read-only"):
        conn.execute(text("UPDATE expenses SET description = 'Changed'"))


def test_cst_m03_corrupt_data_aborts_with_the_tour_id(legacy_database: Any) -> None:
    url, engine = legacy_database
    with engine.begin() as conn:
        ids = _seed_tour(conn, corrupt=True)
    done = _alembic(url, "upgrade", "head")
    assert done.returncode != 0
    assert str(ids["tour"]) in done.stderr
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('public.ledgers')")) is None  # nothing half-migrated
