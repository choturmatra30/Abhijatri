"""E10: staff maintenance of prices, season dates and advisories (Docs/api/API.md 5.24.4).
Test IDs PLN-E10-01 to PLN-E10-10."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import planner_support as P
import pytest
import test_admin as admin
import test_auth as support
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.planner.service import today

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration

ADMIN = "/api/v1/admin/planner"


def moderator(client: TestClient, session: Session, fake: support.FakeGoTrue, email: str = "mod@example.com") -> TestClient:
    return admin.staff_client(client, session, fake, email, "moderator", "203.0.113.60")


def record_body(item_id: Any, **overrides: Any) -> dict[str, Any]:
    body = {
        "item_id": str(item_id), "tier": "standard", "unit": "per_room", "capacity": 2, "low": 2500, "expected": 2800,
        "high": 3200, "source_type": "verified_operator", "source_ref": "Rate card, front desk, checked by phone",
        "publisher": "Hotel Test", "verified_on": today().isoformat(), "licence": "Facts only", "researcher": "Staff tester",
    }
    body.update(overrides)
    return body


def actions(session: Session) -> list[str]:
    session.expire_all()
    return [e.action for e in session.scalars(select(AuditEvent).order_by(AuditEvent.occurred_at, AuditEvent.id))]


def estimate(client: TestClient, cat: P.Catalogue, **overrides: Any) -> Any:
    return client.post("/api/v1/planner/estimates", json=P.trip(cat, **overrides)).json()


# PLN-E10-01: hidden from the public and from members; open to moderators and superadmins.
def test_access(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    P.build(postgres_session)
    assert client.get(f"{ADMIN}/records").status_code == 401
    member = admin.staff_client(client, postgres_session, fake, "member@example.com", None, "203.0.113.61")
    assert member.get(f"{ADMIN}/records").status_code == 404
    assert member.get("/api/v1/admin/advisories", params={"destination_id": str(uuid.uuid4())}).status_code == 404
    response = moderator(client, postgres_session, fake).get(f"{ADMIN}/records")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store" and len(response.json()) == 7
    superadmin = admin.staff_client(client, postgres_session, fake, "boss@example.com", "superadmin", "203.0.113.62")
    assert superadmin.get(f"{ADMIN}/coverage").status_code == 200


# PLN-E10-02: a draft is invisible until published; both steps are audited with the actor.
def test_create_publish_and_audit(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    cat.records["room"].status = "retired"
    postgres_session.commit()
    created = staff.post(f"{ADMIN}/records", json=record_body(cat.items["room"].id))
    assert created.status_code == 201, created.text
    record = created.json()
    assert record["status"] == "draft" and record["is_demo"] is False and record["freshness"] == "fresh"
    assert estimate(client, cat, choices={"intercity_transport": "bus"})["no_data"] == []  # room not chosen: fine
    published = staff.post(f"{ADMIN}/records/{record['id']}/publish", headers={"If-Match": '"1"'})
    assert published.status_code == 200 and published.json()["version"] == 2
    room = next(ln for ln in estimate(client, cat)["lines"] if ln["item_key"] == "room")
    assert room["record_id"] == record["id"] and room["cost"]["expected"] == "11200"  # 2,800 x 2 rooms x 2 nights
    assert actions(postgres_session)[-2:] == ["planner_record.created", "planner_record.published"]
    event = postgres_session.scalars(select(AuditEvent).where(AuditEvent.action == "planner_record.created")).one()
    assert event.actor_user_id is not None and event.target_id == record["id"]
    assert staff.post(f"{ADMIN}/records/{record['id']}/publish").status_code == 409  # already published


# PLN-E10-03: the record contract (Cost-Planner.md 4) as field errors.
@pytest.mark.parametrize(
    ("override", "field", "code"),
    [
        ({"low": 3000, "expected": 2800}, "expected", "AMOUNT_ORDER"),
        ({"capacity": None}, "capacity", "REQUIRED"),
        ({"unit": "per_person"}, "capacity", "NOT_ALLOWED"),
        ({"unit": "per_group", "basis": None}, "basis", "REQUIRED"),
        ({"verified_on": "2099-01-01"}, "verified_on", "IN_FUTURE"),
        ({"valid_until": "2000-01-01"}, "valid_until", "BEFORE_VERIFIED_ON"),
        ({"source_type": "rumour"}, "source_type", "INVALID_VALUE"),
        ({"is_demo": True}, "is_demo", "UNKNOWN_FIELD"),
    ],
)
def test_record_validation(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue, override: dict[str, Any], field: str, code: str) -> None:
    cat = P.build(postgres_session)
    response = moderator(client, postgres_session, fake).post(f"{ADMIN}/records", json=record_body(cat.items["room"].id, **override))
    assert response.status_code == 422
    assert {"field": field, "code": code} in response.json()["error"]["field_errors"]


# PLN-E10-04: edits are versioned; before and after are kept in the audit row.
def test_update_with_version_and_history(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    rec = cat.records["meals"]
    ok = staff.patch(f"{ADMIN}/records/{rec.id}", json={"expected": 260, "high": 320, "reason": "New menu"}, headers={"If-Match": '"1"'})
    assert ok.status_code == 200 and ok.json()["version"] == 2 and ok.headers["etag"] == '"2"'
    stale = staff.patch(f"{ADMIN}/records/{rec.id}", json={"expected": 270}, headers={"If-Match": '"1"'})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "EDIT_CONFLICT"
    bad = staff.patch(f"{ADMIN}/records/{rec.id}", json={"expected": 999})  # above high
    assert bad.status_code == 422
    event = postgres_session.scalars(select(AuditEvent).where(AuditEvent.action == "planner_record.updated")).one()
    assert event.event_metadata["before"]["expected"] == 250 and event.event_metadata["after"]["expected"] == 260 and event.reason == "New menu"


# PLN-E10-05: retiring removes a record from estimates; verifying refreshes a stale one.
def test_retire_and_verify(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    launch = cat.records["launch"]
    launch.verified_on = today() - timedelta(days=200)
    postgres_session.commit()
    trip = {"choices": {"intercity_transport": "launch"}}
    assert "stale" in [w["code"] for w in estimate(client, cat, **trip)["warnings"]]
    assert staff.get(f"{ADMIN}/records", params={"freshness": "stale"}).json()[0]["id"] == str(launch.id)
    verified = staff.post(f"{ADMIN}/records/{launch.id}/verify", json={"source_ref": "Called the operator", "expected": 950, "high": 1050})
    assert verified.status_code == 200 and verified.json()["verified_on"] == today().isoformat() and verified.json()["freshness"] == "fresh"
    fresh = estimate(client, cat, **trip)
    assert "stale" not in [w["code"] for w in fresh["warnings"]] and fresh["lines"][0]["cost"]["expected"] == "3800"
    retired = staff.post(f"{ADMIN}/records/{launch.id}/retire", json={"reason": "Service stopped"})
    assert retired.status_code == 200 and retired.json()["status"] == "retired"
    assert client.post("/api/v1/planner/estimates", json=P.trip(cat, **trip)).status_code == 422  # launch left the catalogue
    assert staff.post(f"{ADMIN}/records/{launch.id}/retire", json={"reason": "again"}).status_code == 409
    assert "planner_record.verified" in actions(postgres_session) and "planner_record.retired" in actions(postgres_session)


# PLN-E10-06: a season date changes the next estimate; duplicates are refused; removal is audited.
def test_season_dates(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    monday = P.next_weekday(0)
    body = {"destination_id": str(cat.destination.id), "day": monday.isoformat(), "band": "peak", "label_bn": "ভিড়", "label_en": "Rush", "source_ref": "Tourism board notice"}
    added = staff.post(f"{ADMIN}/season-dates", json=body)
    assert added.status_code == 201
    room = next(ln for ln in estimate(client, cat)["lines"] if ln["item_key"] == "room")
    assert room["periods"] == "2.3"  # Monday night 1.30 + Tuesday night 1.00
    assert staff.post(f"{ADMIN}/season-dates", json=body).status_code == 422
    listed = staff.get(f"{ADMIN}/season-dates", params={"destination_id": str(cat.destination.id)}).json()
    assert [d["band"] for d in listed] == ["peak"]
    removed = staff.request("DELETE", f"{ADMIN}/season-dates/{added.json()['id']}", json={"reason": "Cancelled festival"})
    assert removed.status_code == 204
    assert next(ln for ln in estimate(client, cat)["lines"] if ln["item_key"] == "room")["periods"] == "2"
    assert actions(postgres_session)[-2:] == ["planner_season.added", "planner_season.removed"]


# PLN-E10-07: coverage shows what research is still missing.
def test_coverage(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    rows = moderator(client, postgres_session, fake).get(f"{ADMIN}/coverage", params={"destination_id": str(cat.destination.id)}).json()["items"]
    bus = next(r for r in rows if r["item_key"] == "bus")
    room = next(r for r in rows if r["item_key"] == "room")
    assert bus["tiers"]["economy"]["state"] == "fresh" and bus["tiers"]["premium"]["state"] == "missing"
    assert room["tiers"]["standard"]["state"] == "fresh" and room["tiers"]["economy"]["state"] == "missing"


# PLN-E10-08: items can be added and edited; a duplicate key is refused.
def test_items(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    body = {"destination_id": str(cat.destination.id), "item_key": "cycle-hire", "category": "local_transport", "selection": "choice",
            "choice_group": "local_transport", "name_bn": "সাইকেল", "name_en": "Cycle hire"}
    created = staff.post(f"{ADMIN}/items", json=body)
    assert created.status_code == 201
    assert staff.post(f"{ADMIN}/items", json=body).status_code == 422
    assert staff.post(f"{ADMIN}/items", json={**body, "item_key": "x-2", "choice_group": None}).status_code == 422
    edited = staff.patch(f"{ADMIN}/items/{created.json()['id']}", json={"name_en": "Bicycle hire", "is_active": False})
    assert edited.json()["name_en"] == "Bicycle hire" and edited.json()["is_active"] is False
    assert [e for e in actions(postgres_session) if e.startswith("planner_item")] == ["planner_item.created", "planner_item.updated"]


# PLN-E10-09: advisories are maintained, audited and visible in the public profile.
def test_advisories(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    body = {
        "destination_id": str(cat.destination.id), "severity": "CAUTION", "title_bn": "সতর্কতা", "title_en": "Road works",
        "text_bn": "রাস্তা মেরামত চলছে।", "text_en": "The main road is under repair.", "effective_on": (today() - timedelta(days=2)).isoformat(),
        "valid_until": (today() + timedelta(days=30)).isoformat(), "source_type": "OFFICIAL", "source_ref": "District notice 12",
        "publisher": "District office", "verified_on": today().isoformat(), "licence": "Public notice", "researcher": "Staff tester",
        "is_published": True,
    }
    created = staff.post("/api/v1/admin/advisories", json=body)
    assert created.status_code == 201, created.text
    advisory_id = created.json()["id"]
    profile = client.get(f"/api/v1/destinations/{cat.destination.id}").json()
    assert "Road works" in [a["title_en"] for a in profile["advisories"]]
    assert staff.post("/api/v1/admin/advisories", json={**body, "valid_until": "2000-01-01"}).status_code == 422
    verified = staff.post(f"/api/v1/admin/advisories/{advisory_id}/verify", json={"source_ref": "Checked again by phone"})
    assert verified.status_code == 200 and verified.json()["source_ref"] == "Checked again by phone"
    expired = staff.post(f"/api/v1/admin/advisories/{advisory_id}/expire", json={"reason": "Road reopened"})
    assert expired.json()["valid_until"] == (today() - timedelta(days=1)).isoformat()
    profile = client.get(f"/api/v1/destinations/{cat.destination.id}").json()
    assert "Road works" not in [a["title_en"] for a in profile["advisories"]]
    assert [e for e in actions(postgres_session) if e.startswith("advisory.")] == ["advisory.created", "advisory.verified", "advisory.expired"]


# PLN-E10-10: a retried record create with the same Idempotency-Key makes one record.
def test_record_create_is_idempotent(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    staff = moderator(client, postgres_session, fake)
    key = {"Idempotency-Key": str(uuid.uuid4())}
    first = staff.post(f"{ADMIN}/records", json=record_body(cat.items["room"].id), headers=key)
    again = staff.post(f"{ADMIN}/records", json=record_body(cat.items["room"].id), headers=key)
    assert first.status_code == again.status_code == 201 and first.json()["id"] == again.json()["id"]
    assert len(staff.get(f"{ADMIN}/records", params={"item_id": str(cat.items["room"].id)}).json()) == 2
