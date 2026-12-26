"""#316: an optional WhatsApp, Telegram or Messenger link on a confirmed tour, for its members only."""

import json
import uuid
from typing import Any

import pytest
import test_admin as admin
import test_auth as support
import test_tours as tours
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import AuditEvent
from app.tours.external_group import app_of, clean
from app.tours.models import Tour, TourMember

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
LINK = "https://chat.whatsapp.com/AbCdEf123456"


@pytest.mark.parametrize(
    ("raw", "stored", "app"),
    [
        (LINK, LINK, "WHATSAPP"), (f"  {LINK}?mode=ac_t#x ", LINK, "WHATSAPP"), ("HTTPS://T.me/+a1B2_c3-d4", "https://t.me/+a1B2_c3-d4", "TELEGRAM"),
        ("https://telegram.me/joinchat/AAAA", "https://telegram.me/joinchat/AAAA", "TELEGRAM"), ("https://m.me/j/AbC123/", "https://m.me/j/AbC123/", "MESSENGER"),
        ("https://www.messenger.com/t/123", "https://www.messenger.com/t/123", "MESSENGER"), ("https://chat.whatsapp.com:443/abc", "https://chat.whatsapp.com/abc", "WHATSAPP"),
    ],
)
def test_allowed_links(raw: str, stored: str, app: str) -> None:
    assert clean(raw) == stored and app_of(stored) == app


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("http://chat.whatsapp.com/abc", "INVALID_FORMAT"), ("chat.whatsapp.com/abc", "INVALID_FORMAT"), ("javascript:alert(1)", "INVALID_FORMAT"),
        ("https://example.com/abc", "HOST_NOT_ALLOWED"), ("https://chat.whatsapp.com.evil.com/abc", "HOST_NOT_ALLOWED"), ("https://evil.com/chat.whatsapp.com", "HOST_NOT_ALLOWED"),
        ("https://chat.whatsapp.com@evil.com/abc", "INVALID_FORMAT"), ("https://evil.com\\@t.me/abc", "INVALID_FORMAT"), ("https://user:pw@t.me/abc", "INVALID_FORMAT"),
        ("https://t.me:8443/abc", "INVALID_FORMAT"), ("https://t.me", "INVALID_FORMAT"), ("https://t.me/", "INVALID_FORMAT"), ("https://t.me/a b", "INVALID_FORMAT"),
        ("https://t.me/../x", "INVALID_FORMAT"), ("https://t.me//evil.com", "INVALID_FORMAT"), ("https://t.me/<b>", "INVALID_FORMAT"), ("https://t.me/%0aabc", "INVALID_FORMAT"),
        ("https://[bad/abc", "INVALID_FORMAT"), ("https://t.me:99999/abc", "INVALID_FORMAT"), ("https://t.me/" + "a" * 300, "TOO_LONG"), ("https://wa.me/8801700000000", "HOST_NOT_ALLOWED"),
    ],
)
def test_refused_links(raw: str, code: str) -> None:
    with pytest.raises(ApiError) as refused:
        clean(raw)
    assert refused.value.field_errors == [{"field": "url", "code": code}]


class Trip:
    def __init__(self, client: TestClient, session: Session, fake: support.FakeGoTrue, *, confirmed: bool = True) -> None:
        self.session = session
        self.owner, self.mate, self.outsider = (tours.verified(client, session, fake, f"{n}@example.com", f"203.0.113.{100 + i}") for i, n in enumerate(("owner", "mate", "outsider")))
        self.tour = tours.create_and_publish(self.owner, tours.destination(session), minimum=2 if confirmed else 3)
        tours.join_and_approve(self.owner, self.mate, self.tour["public_id"])
        self.path = f"/api/v1/tours/{self.tour['public_id']}"

    def put(self, who: TestClient, url: str = LINK) -> Any:
        return who.put(f"{self.path}/external-group", json={"url": url})

    def seen_by(self, who: TestClient) -> Any:
        self.session.expire_all()
        return who.get(self.path).json()["external_group"]

    def notices(self) -> list[str]:
        self.session.expire_all()
        return [m["body"] for m in self.owner.get(f"{self.path}/messages").json()["items"] if m["kind"] == "SYSTEM"]


@pytest.fixture()
def trip(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> Trip:
    return Trip(client, postgres_session, fake)


@pytest.mark.integration
def test_organisers_add_it_members_see_it_and_nobody_else_does(trip: Trip) -> None:
    assert trip.seen_by(trip.owner) is None
    refused = trip.put(trip.mate)
    assert refused.status_code == 403, refused.text
    assert trip.put(trip.outsider).status_code == 404
    bad = trip.put(trip.owner, "https://example.com/x")
    assert bad.status_code == 422 and bad.json()["error"]["field_errors"] == [{"field": "url", "code": "HOST_NOT_ALLOWED"}]
    added = trip.put(trip.owner, LINK + "?utm=1")
    assert added.status_code == 200 and added.json()["external_group"]["url"] == LINK, added.text
    assert trip.put(trip.owner).status_code == 200  # the same link again changes nothing
    for member in (trip.owner, trip.mate):
        group = trip.seen_by(member)
        assert (group["url"], group["app"]) == (LINK, "WHATSAPP") and group["set_at"]
    for page in (trip.outsider.get(f"{trip.path}/summary"), trip.mate.get(f"{trip.path}/summary"), trip.outsider.get("/api/v1/tours/search"), trip.mate.get("/api/v1/me/tours")):
        assert page.status_code == 200 and "chat.whatsapp.com" not in page.text
    assert trip.outsider.get(trip.path).status_code == 404
    assert trip.notices().count("The organiser added a WhatsApp group.") == 1


@pytest.mark.integration
def test_a_co_organiser_may_and_a_member_whose_place_is_paused_sees_nothing(trip: Trip) -> None:
    mate = next(m for m in trip.owner.get(trip.path).json()["members_list"] if not m["is_you"])
    assert trip.owner.post(f"{trip.path}/members/{mate['member_id']}/role", json={"role": "CO_ORGANIZER"}).status_code == 200
    assert trip.put(trip.mate, "https://t.me/+abc").status_code == 200
    assert trip.seen_by(trip.owner)["app"] == "TELEGRAM"
    trip.session.execute(update(TourMember).where(TourMember.id == uuid.UUID(mate["member_id"])).values(state="INACTIVE"))
    trip.session.commit()
    assert trip.seen_by(trip.mate) is None and trip.seen_by(trip.owner) is not None


@pytest.mark.integration
def test_removing_hides_it_for_everyone_and_the_address_is_never_logged(trip: Trip) -> None:
    trip.put(trip.owner)
    assert trip.mate.delete(f"{trip.path}/external-group").status_code == 403
    for _ in range(2):
        gone = trip.owner.delete(f"{trip.path}/external-group")
        assert gone.status_code == 200 and gone.json()["external_group"] is None
    assert trip.seen_by(trip.owner) is None and trip.seen_by(trip.mate) is None
    assert trip.notices().count("The outside group link was removed.") == 1
    events = [e for e in trip.session.scalars(select(AuditEvent)) if e.action.startswith("tour.group_link")]
    assert sorted(e.action for e in events) == ["tour.group_link_removed", "tour.group_link_set"]
    assert "AbCdEf" not in json.dumps([str(e.__dict__) for e in events]) and "AbCdEf" not in json.dumps(trip.notices())


@pytest.mark.integration
def test_only_after_confirmation(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    trip = Trip(client, postgres_session, fake, confirmed=False)
    refused = trip.put(trip.owner)
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "TRANSITION_NOT_ALLOWED"
    assert trip.seen_by(trip.owner) is None


@pytest.mark.integration
def test_cancelling_removes_it(trip: Trip) -> None:
    trip.put(trip.owner)
    assert trip.owner.post(f"{trip.path}/cancel", json={"reason": "Plans changed"}).status_code == 200
    trip.session.expire_all()
    row = trip.session.scalar(select(Tour).where(Tour.public_id == trip.tour["public_id"]))
    assert row is not None and (row.external_group_url, row.external_group_set_by, row.external_group_set_at) == (None, None, None)
    assert trip.seen_by(trip.mate) is None
    assert trip.put(trip.owner).status_code == 422


@pytest.mark.integration
def test_staff_see_which_app_and_can_remove_it_and_a_suspension_clears_it(trip: Trip, client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    moderator = admin.staff_client(client, postgres_session, fake, "mod@example.com", "moderator", "203.0.113.110")
    ops = f"/api/v1/admin/tours/{trip.tour['public_id']}"
    trip.put(trip.owner)
    detail = moderator.get(ops)
    assert detail.json()["external_group"] == "WHATSAPP" and "chat.whatsapp.com" not in detail.text
    removed = moderator.post(f"{ops}/external-group/remove", json={"reason_code": "safety"})
    assert removed.status_code == 200, removed.text
    assert trip.seen_by(trip.mate) is None and moderator.get(ops).json()["external_group"] is None
    assert moderator.post(f"{ops}/external-group/remove", json={"reason_code": "safety"}).status_code == 422
    assert trip.owner.post(f"{ops}/external-group/remove", json={"reason_code": "safety"}).status_code in (403, 404)
    trip.put(trip.owner)
    assert moderator.post(f"{ops}/suspend", json={"reason_code": "safety"}).status_code == 200
    assert trip.put(trip.owner).json()["error"]["code"] == "TOUR_SUSPENDED"
    assert moderator.post(f"{ops}/restore", json={"reason_code": "resolved"}).status_code == 200
    assert trip.seen_by(trip.owner) is None, "a restored tour does not get its old link back"
