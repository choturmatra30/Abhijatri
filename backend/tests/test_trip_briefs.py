"""E09: Saved Trip Briefs (Docs/api/API.md 5.24.3). Test IDs PLN-E09-01 to PLN-E09-10."""

from __future__ import annotations

import uuid
from typing import Any

import planner_support as P
import pytest
import test_admin as admin
import test_auth as support
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.planner.briefs import MAX_BRIEFS_PER_MEMBER
from app.planner.models import TripBrief

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration

BASE = "/api/v1/trip-briefs"
PHONE = "+8801711000000"


def member(client: TestClient, session: Session, fake: support.FakeGoTrue, email: str = "traveller@example.com", ip: str = "203.0.113.40") -> TestClient:
    return admin.staff_client(client, session, fake, email, None, ip, aal="aal1")


def brief_body(cat: P.Catalogue, **overrides: Any) -> dict[str, Any]:
    body = {
        "title": "Winter trip with friends",
        "trip": P.trip(cat),
        "notes": "Book the bus a week ahead.",
        "contacts": [{"name": "Hotel desk", "phone": PHONE, "note": "Ask for room 4"}],
    }
    body.update(overrides)
    return body


# PLN-E09-01
def test_briefs_need_a_member_session_and_csrf(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    assert client.get(BASE).status_code == 401
    assert client.post(BASE, json=brief_body(cat)).status_code == 401
    browser = member(client, postgres_session, fake)
    no_csrf = TestClient(browser.app, base_url="https://localhost", headers={"Origin": support.ORIGIN, "X-Forwarded-For": "203.0.113.41"})
    no_csrf.cookies.update(browser.cookies)
    assert no_csrf.post(BASE, json=brief_body(cat)).status_code == 403
    assert browser.get(BASE).headers["cache-control"] == "no-store"


# PLN-E09-02: the server calculates; contacts are sealed at rest.
def test_create_calculates_on_the_server_and_seals_contacts(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    response = browser.post(BASE, json=brief_body(cat))
    assert response.status_code == 201, response.text
    body = response.json()
    assert response.headers["etag"] == '"1"' and response.headers["location"] == f"{BASE}/{body['id']}"
    assert body["estimate"]["total"]["expected"] == "26000" and body["display_total_expected"] == 26000
    assert body["contacts"][0]["phone"] == PHONE and body["catalogue_changed"] is False
    raw = postgres_session.execute(text("SELECT contacts_enc, estimate::text, inputs::text FROM trip_briefs")).one()
    assert PHONE.encode() not in bytes(raw.contacts_enc) and PHONE not in raw.estimate and PHONE not in raw.inputs
    assert browser.post(BASE, json={**brief_body(cat), "trip": {**P.trip(cat), "estimate": {"total": 1}}}).status_code == 422


# PLN-E09-03: a retried create returns the same brief and stores no contact in the idempotency table.
def test_create_is_idempotent_without_storing_personal_data(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    key = {"Idempotency-Key": str(uuid.uuid4())}
    first = browser.post(BASE, json=brief_body(cat), headers=key)
    again = browser.post(BASE, json=brief_body(cat), headers=key)
    assert first.status_code == again.status_code == 201 and first.json()["id"] == again.json()["id"]
    assert postgres_session.scalar(select(func.count()).select_from(TripBrief)) == 1
    stored = postgres_session.execute(text("SELECT response::text FROM request_idempotency")).scalars().all()
    assert stored and all(PHONE not in s for s in stored)
    other = browser.post(BASE, json=brief_body(cat, title="Different"), headers=key)
    assert other.status_code == 409 and other.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


# PLN-E09-04: another member's brief does not exist for you.
def test_briefs_are_private_to_their_owner(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    owner = member(client, postgres_session, fake)
    brief_id = owner.post(BASE, json=brief_body(cat)).json()["id"]
    stranger = member(client, postgres_session, fake, "stranger@example.com", "203.0.113.42")
    for method, path in (("get", ""), ("patch", ""), ("delete", ""), ("post", "/copy"), ("post", "/recalculate")):
        kwargs = {"json": {"title": "Mine now"}} if method == "patch" else {}
        assert getattr(stranger, method)(f"{BASE}/{brief_id}{path}", **kwargs).status_code == 404, (method, path)
    assert stranger.get(BASE).json()["items"] == []


# PLN-E09-05: If-Match protects against a lost update.
def test_updates_use_the_version(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    brief_id = browser.post(BASE, json=brief_body(cat)).json()["id"]
    ok = browser.patch(f"{BASE}/{brief_id}", json={"notes": "Changed", "contacts": []}, headers={"If-Match": '"1"'})
    assert ok.status_code == 200 and ok.json()["version"] == 2 and ok.json()["contacts"] == [] and ok.headers["etag"] == '"2"'
    stale = browser.patch(f"{BASE}/{brief_id}", json={"notes": "Older tab"}, headers={"If-Match": '"1"'})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "EDIT_CONFLICT"
    assert browser.get(f"{BASE}/{brief_id}").json()["notes"] == "Changed"
    assert browser.patch(f"{BASE}/{brief_id}", json={"notes": "x"}, headers={"If-Match": "abc"}).status_code == 422


# PLN-E09-06: recalculating picks up price changes and reports them.
def test_recalculate_uses_the_current_catalogue(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    brief_id = browser.post(BASE, json=brief_body(cat)).json()["id"]
    cat.records["meals"].expected = 260
    postgres_session.commit()
    listed = browser.get(BASE).json()["items"][0]
    assert listed["catalogue_changed"] is True and listed["display_total_expected"] == 26000  # the snapshot is unchanged
    result = browser.post(f"{BASE}/{brief_id}/recalculate").json()
    assert result["changed"] is True and result["previous_display_total"]["expected"] == 26000
    assert result["brief"]["estimate"]["total"]["expected"] == "26360" and result["brief"]["catalogue_changed"] is False


# PLN-E09-07: copy reseals the contacts for the new row; delete is permanent.
def test_copy_and_delete(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    original = browser.post(BASE, json=brief_body(cat)).json()
    copy = browser.post(f"{BASE}/{original['id']}/copy")
    assert copy.status_code == 201
    assert copy.json()["id"] != original["id"] and copy.json()["title"].endswith("(copy)")
    assert copy.json()["contacts"] == original["contacts"]
    assert browser.delete(f"{BASE}/{original['id']}").status_code == 204
    assert browser.get(f"{BASE}/{original['id']}").status_code == 404
    assert browser.get(f"{BASE}/{copy.json()['id']}").status_code == 200


# PLN-E09-08: keyset paging, newest change first.
def test_list_pages_with_a_cursor(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    ids = [browser.post(BASE, json=brief_body(cat, title=f"Trip {i}")).json()["id"] for i in range(3)]
    first = browser.get(BASE, params={"limit": 2}).json()
    assert [b["id"] for b in first["items"]] == ids[::-1][:2] and first["next_cursor"]
    rest = browser.get(BASE, params={"limit": 2, "after": first["next_cursor"]}).json()
    assert [b["id"] for b in rest["items"]] == [ids[0]] and rest["next_cursor"] is None
    assert browser.get(BASE, params={"after": "not-a-cursor"}).status_code == 422


# PLN-E09-09: a member can keep at most 50 briefs.
def test_the_brief_limit(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    created = browser.post(BASE, json=brief_body(cat)).json()
    row = postgres_session.get(TripBrief, uuid.UUID(created["id"]))
    assert row is not None
    for _ in range(MAX_BRIEFS_PER_MEMBER - 1):
        postgres_session.add(TripBrief(owner_user_id=row.owner_user_id, destination_id=row.destination_id, title="x", inputs=row.inputs,
                                       estimate=row.estimate, rules_version=row.rules_version, catalogue_version=row.catalogue_version))
    postgres_session.commit()
    refused = browser.post(BASE, json=brief_body(cat))
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "TRIP_BRIEF_LIMIT"
    assert browser.post(f"{BASE}/{created['id']}/copy").status_code == 409


# PLN-E09-10: input limits apply to briefs as to estimates.
@pytest.mark.parametrize(
    "override",
    [
        {"title": ""},
        {"notes": "x" * 2001},
        {"contacts": [{"name": "A"}] * 6},
        {"contacts": [{"name": "A", "phone": "call me"}]},
    ],
)
def test_brief_validation(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue, override: dict[str, Any]) -> None:
    cat = P.build(postgres_session)
    browser = member(client, postgres_session, fake)
    response = browser.post(BASE, json=brief_body(cat, **override))
    assert response.status_code == 422 and "call me" not in response.text
