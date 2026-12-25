"""#312: nobody sees another member's email address, "Md. Rafi" is Rafi, and a person has one name on every tab."""

import json
import uuid
from typing import Any

import pytest
import test_auth as support
import test_tours as tours
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuditEvent, User
from app.names import distinct_labels, public_name, short_labels, short_name, stored_forms
from app.tours import system_text
from app.tours.models import ChatMessage, Tour

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("Md. Rafi Hasan", "Rafi"), ("Md Rafi", "Rafi"), ("MD.Rafi Hasan", "Rafi"), ("Md. Abdullah", "Abdullah"), ("Mohammad Shahriar Kabir", "Shahriar"),
        ("Dr. Md. Kamal Uddin", "Kamal"), ("Sk. Nadia", "Nadia"), ("Mst. Asha Begum", "Asha"), ("Mrs. Tania", "Tania"), ("মো. রাফি হাসান", "রাফি"), ("মোঃ রাফি", "রাফি"),
        ("Rafi", "Rafi"), ("  Nadia   Islam ", "Nadia"), ("Mdhusudan Das", "Mdhusudan"), ("Mohammad", "Mohammad"), ("Md. Sheikh", "Sheikh"),
        ("asha@example.com", "Member"), ("Asha asha@example.com", "Member"), ("", "Traveller"), (None, "Traveller"), ("Deleted member", "Deleted member"),
    ],
)
def test_short_name(name: str | None, shown: str) -> None:
    assert short_name(name) == shown


def test_a_clash_adds_an_initial_only_when_it_helps() -> None:
    assert distinct_labels([(1, "Abdullah Sorwar"), (2, "Md. Abdullah Khan"), (3, "Nila Das")]) == {1: "Abdullah S.", 2: "Abdullah K.", 3: "Nila"}
    assert distinct_labels([(1, "Rafi Ahmed"), (2, "Rafi Ahmed")]) == {1: "Rafi", 2: "Rafi (2)"}
    assert distinct_labels([(1, "Rafi"), (2, "rafi Hasan"), (3, "Rafi Hossain")]) == {1: "Rafi", 2: "rafi H.", 3: "Rafi H. (2)"}
    assert distinct_labels([(1, "রাফি হাসান"), (2, "রাফি কবির")]) == {1: "রাফি হা.", 2: "রাফি ক."}
    assert distinct_labels([(1, "a@example.com"), (2, "b@example.com")]) == {1: "Member", 2: "Member (2)"}
    assert distinct_labels([(1, "Deleted member"), (2, "Deleted member")]) == {1: "Deleted member", 2: "Deleted member"}
    assert short_labels([(1, "X" * 90 + " Y"), (2, "X" * 90 + " Z")])[1] == "X" * 57 + " Y."


def test_the_full_name_and_the_old_chat_lines_hide_an_address() -> None:
    assert [public_name(n) for n in ("Md. Rafi Hasan", "a@example.com", "", None)] == ["Md. Rafi Hasan", "Member", "Member", "Member"]
    assert system_text.both("asha@example.com joined the tour.") == ("একজন সদস্য ট্যুরে যোগ দিয়েছেন।", "Member joined the tour.")
    assert system_text.both("Md. left the tour.") == ("একজন সদস্য ট্যুর ছেড়েছেন।", "Member left the tour.")
    assert {"Md.", "Rafi", "Rafi H.", "Rafi (2)", "Rafi H. (2)"} <= stored_forms("Md. Rafi Hasan")


class Trip:
    """Three members; the names are set before anyone joins."""

    def __init__(self, client: TestClient, session: Session, fake: support.FakeGoTrue, **names: str) -> None:
        self.session, self.names = session, names
        self.people = {who: tours.verified(client, session, fake, f"{who}@example.com", f"203.0.113.{70 + i}") for i, who in enumerate(names)}
        self.uid = {who: uuid.UUID(str(fake.users[f"{who}@example.com"]["id"])) for who in names}
        for who, name in names.items():
            session.execute(update(User).where(User.id == self.uid[who]).values(display_name=name))
        session.commit()
        owner, *others = self.people.values()
        self.tour = tours.create_and_publish(owner, tours.destination(session), minimum=len(names))
        for other in others:
            tours.join_and_approve(owner, other, self.tour["public_id"])

    def get(self, who: str, path: str = "") -> Any:
        self.session.expire_all()
        answer = self.people[who].get(f"/api/v1/tours/{self.tour['public_id']}{path}")
        assert answer.status_code == 200, answer.text
        return answer.json()


@pytest.mark.integration
def test_one_name_on_every_tab_and_no_address_anywhere(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    trip = Trip(client, postgres_session, fake, asha="Md. Rafi Hasan", nila="Rafi Karim", mitu="mitu@example.com")
    pid = trip.tour["public_id"]
    for who in trip.people:
        assert trip.people[who].post(f"/api/v1/tours/{pid}/messages", json={"client_msg_id": str(uuid.uuid4()), "body": f"hello from {who}"}).status_code == 201
    expected = {"Rafi H.", "Rafi K.", "Member"}
    for who in ("asha", "nila"):
        workspace, chat, budget, safety = trip.get(who), trip.get(who, "/messages"), trip.get(who, "/budget"), trip.get(who, "/safety")
        assert {m["first_name"] for m in workspace["members_list"]} == expected
        assert {m["name"] for m in workspace["members_list"]} == {"Md. Rafi Hasan", "Rafi Karim", "Member"}
        assert {m["sender"] for m in chat["items"] if m["sender"]} == expected
        assert {m["name"] for m in safety["members"]} == (expected if who == "asha" else set()), "the safety list is for organisers"
        for page in (workspace, chat, budget, safety):
            assert "mitu@example.com" not in json.dumps(page)
    ledger = trip.people["asha"].get(f"/api/v1/ledgers/{trip.get('asha', '/budget')['ledger_id']}")
    assert ledger.status_code == 200, ledger.text
    assert "mitu@example.com" not in ledger.text and {p["label"] for p in ledger.json()["participants"]} == expected


@pytest.mark.integration
def test_the_joined_notice_names_the_person(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    trip = Trip(client, postgres_session, fake, asha="Asha Roy", nila="Md. Kamal Uddin")
    late = tours.verified(client, postgres_session, fake, "late@example.com", "203.0.113.79")
    postgres_session.execute(update(User).where(User.email == "late@example.com").values(display_name="Md. Rafi"))
    postgres_session.commit()
    tours.join_and_approve(trip.people["asha"], late, trip.tour["public_id"])
    assert "Rafi joined the tour." in [m["body"] for m in trip.get("asha", "/messages")["items"]]


@pytest.mark.integration
def test_deleting_an_account_still_takes_every_form_of_the_name_out_of_the_notices(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    from app.accounts import service as accounts
    from app.tours.policy import now

    trip = Trip(client, postgres_session, fake, asha="Asha Roy", nila="Md. Kamal Uddin")
    tour = postgres_session.scalar(select(Tour).where(Tour.public_id == trip.tour["public_id"]))
    assert tour is not None
    for i, name in enumerate(("Md.", "Kamal", "Kamal U.", "Asha")):
        postgres_session.add(ChatMessage(tour_id=tour.id, seq=900 + i, kind="SYSTEM", body=f"{name} joined the tour."))
    postgres_session.commit()
    accounts._erase(postgres_session, postgres_session.get_one(User, trip.uid["nila"]), now())  # noqa: SLF001
    postgres_session.commit()
    bodies = list(postgres_session.scalars(select(ChatMessage.body).where(ChatMessage.seq >= 900).order_by(ChatMessage.seq)))
    assert bodies == ["Deleted member joined the tour."] * 3 + ["Asha joined the tour."]


@pytest.mark.integration
def test_an_account_named_by_its_address_chooses_a_name_once(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    member = tours.verified(client, postgres_session, fake, "old@example.com", "203.0.113.90")
    uid = uuid.UUID(str(fake.users["old@example.com"]["id"]))

    def put(name: str) -> Any:
        return member.put("/api/v1/auth/display-name", json={"display_name": name})

    assert put("Someone Else").status_code == 422, "an account with a real name cannot rename itself here"
    postgres_session.execute(update(User).where(User.id == uid).values(display_name="old@example.com"))
    postgres_session.commit()
    for bad, code in (("new@example.com", "INVALID_VALUE"), ("   ", "TOO_SHORT"), ("x" * 81, "TOO_LONG")):
        refused = put(bad)
        assert refused.status_code == 422 and refused.json()["error"]["field_errors"] == [{"field": "display_name", "code": code}], refused.text
    assert put("Abhijatri Admin").json()["error"]["code"] == "RESERVED_DISPLAY_NAME"
    chosen = put("  Md. Rafi Hasan ")
    assert chosen.status_code == 200 and chosen.json() == {"display_name": "Md. Rafi Hasan"}, chosen.text
    assert member.get("/api/v1/auth/session").json()["user"]["display_name"] == "Md. Rafi Hasan"
    assert put("Another Name").status_code == 422
    postgres_session.expire_all()
    [event] = postgres_session.scalars(select(AuditEvent).where(AuditEvent.action == "account.name_chosen"))
    assert "Rafi" not in str(event.event_metadata if hasattr(event, "event_metadata") else event.__dict__) and "old@" not in str(event.__dict__)
