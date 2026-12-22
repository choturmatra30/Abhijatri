"""People, communities and content for the Community tests.

Unlike the older helpers, every request here gets its own database session, as in production. So a test sees only
what was committed, and requests from several threads really compete for the same rows.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import test_admin as admin
import test_auth as support
import test_media as photos
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app import abuse, reasons
from app.community import limits, moderation
from app.community.models import Community, CommunityMembership
from app.config import get_settings
from app.db import get_session
from app.models import AuditEvent, Destination, DestinationStatus, ModerationTask, OutboxEvent
from app.storage import get_storage

API, ADMIN = "/api/v1", "/api/v1/admin/community"
FIRST_REASON = {decision: reasons.GROUPS[group][1][0].code for decision, group in moderation.GROUP.items()}


def ok(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, f"{response.request.method} {response.request.url.path}: {response.status_code} {response.text}"
    return response.json() if response.content else None


def refused(response: Any, status: int, code: str, field_name: str | None = None) -> Any:
    body = response.json()
    assert (response.status_code, body["error"]["code"]) == (status, code), f"{response.request.method} {response.request.url.path}: {response.text}"
    if field_name is not None:
        assert field_name in [e["field"] for e in body["error"]["field_errors"]], response.text
    return body["error"]


@dataclass
class Person:
    name: str
    uid: uuid.UUID
    browser: TestClient

    def get(self, path: str, **params: Any) -> Any:
        return self.browser.get(path if path.startswith("/api") else API + path, params={k: v for k, v in params.items() if v is not None})

    def _send(self, method: str, path: str, body: dict[str, Any] | None, key: str | None) -> Any:
        headers = {"Idempotency-Key": key} if key else {}
        return self.browser.request(method, path if path.startswith("/api") else API + path, json=body if body is not None else {}, headers=headers)

    def post(self, path: str, body: dict[str, Any] | None = None, key: str | None = None) -> Any:
        return self._send("POST", path, body, key)

    def put(self, path: str, body: dict[str, Any], key: str | None = None) -> Any:
        return self._send("PUT", path, body, key)

    def patch(self, path: str, body: dict[str, Any], key: str | None = None) -> Any:
        return self._send("PATCH", path, body, key)


@dataclass
class World:
    template: TestClient
    db: Session
    auth: support.FakeGoTrue
    storage: photos.MediaStorage
    people: dict[str, Person] = field(default_factory=dict)

    # ---- people ----

    def person(self, name: str, *, verified: bool = True, role: str | None = None, auth_age: int = 0) -> Person:
        if name in self.people:
            return self.people[name]
        email, number = f"{name}@example.com", len(self.people) + 10
        uid = admin._make_user(self.db, self.auth, email, name.title())  # noqa: SLF001
        browser = admin.staff_client(self.template, self.db, self.auth, email, role, f"198.51.{number // 200}.{number % 200 + 1}", aal="aal2" if role else "aal1", auth_age=auth_age)
        if verified and role is None:
            admin.make_verified(self.db, uid)
        self.people[name] = Person(name, uid, browser)
        return self.people[name]

    def moderator(self, name: str = "staffmod") -> Person:
        return self.person(name, role="moderator")

    def superadmin(self, name: str = "staffsuper") -> Person:
        return self.person(name, role="superadmin")

    # ---- communities ----

    def destination(self, name: str = "Sajek") -> Destination:
        place = Destination(status=DestinationStatus.PUBLISHED, name_bn="সাজেক", name_en=name)
        self.db.add(place)
        self.db.commit()
        return place

    def private(self, owner: str = "owner", *members: str, name: str = "Weekend hikers", **body: Any) -> str:
        """A private community with these members already in it; returns its slug."""
        slug: str = ok(self.person(owner).post("/communities", {"name_en": name, **body}), 201)["slug"]
        for member in members:
            self.add(slug, member)
        return slug

    def open(self, slug: str = "solo-travel", *members: str, kind: str = "TOPIC", **body: Any) -> str:
        ok(self.superadmin().post(f"{ADMIN}/communities", {"kind": kind, "slug": slug, "name_en": slug.replace("-", " ").title(), **body}), 201)
        for member in members:
            ok(self.person(member).post(f"/communities/{slug}/membership"))
        return slug

    def community(self, slug: str) -> Community:
        self.db.expire_all()
        found = self.db.scalar(select(Community).where(Community.slug == slug))
        assert found is not None
        return found

    def add(self, slug: str, name: str, *, role: str = "MEMBER", published: int = 0) -> None:
        """Put someone in directly, to set a scene without going through the join flow."""
        person, community = self.person(name), self.community(slug)
        row = self.db.get(CommunityMembership, (community.id, person.uid)) or CommunityMembership(community_id=community.id, user_id=person.uid)
        row.role, row.status, row.published_posts, row.role_since = role, "ACTIVE", published, datetime.now(UTC) if role != "MEMBER" else None
        self.db.add(row)
        self.db.commit()

    def trust(self, slug: str, name: str, published: int = 3) -> None:
        self.member(slug, name).published_posts = published
        self.db.commit()

    def member(self, slug: str, name: str) -> CommunityMembership:
        row = self.db.get(CommunityMembership, (self.community(slug).id, self.person(name).uid))
        assert row is not None
        return row

    # ---- content ----

    def post(self, slug: str, name: str, **extra: Any) -> Any:
        body = {
            "kind": "TIP", "title": "Carry cash to the market", "body": "The market beyond the bridge does not take cards.", "language": "EN",
            "client_id": str(uuid.uuid4()), **extra,
        }
        return self.person(name).post(f"/communities/{slug}/posts", body)

    def published(self, slug: str, name: str, **extra: Any) -> dict[str, Any]:
        """A post that is live at once, because its author is made a trusted member first."""
        self.trust(slug, name, 50)
        made = ok(self.post(slug, name, **extra), 201)
        assert made["status"] == "PUBLISHED", made
        return dict(made)

    def reply(self, post_id: str, name: str, body: str = "Thanks, this helped us a lot.", **extra: Any) -> Any:
        return self.person(name).post(f"/community-posts/{post_id}/replies", {"body": body, "client_id": str(uuid.uuid4()), **extra})

    def report(self, kind: str, target_id: str, name: str, reason: str = "spam", **extra: Any) -> Any:
        return self.person(name).post("/community-reports", {"target_kind": kind, "target_id": target_id, "reason": reason, **extra})

    def decide(self, slug: str, name: str, kind: str, target_id: Any, decision: str, version: int, **extra: Any) -> Any:
        body = {"decision": decision, "reason_code": FIRST_REASON[decision], "expected_version": version, **extra}
        return self.person(name).post(f"/communities/{slug}/moderation/{kind}/{target_id}/decisions", body)

    def task(self, subject_id: Any, task_type: str = "community_content") -> ModerationTask | None:
        self.db.expire_all()
        return self.db.scalar(select(ModerationTask).where(ModerationTask.subject_id == uuid.UUID(str(subject_id)), ModerationTask.task_type == task_type, ModerationTask.status == "open"))

    def staff_decide(self, staff: Person, kind: str, target_id: Any, decision: str, version: int, *, task_type: str = "community_content", **extra: Any) -> Any:
        """Claim the open task and decide with its lease, as the dashboard does."""
        task = self.task(target_id, task_type)
        assert task is not None, f"no open {task_type} task"
        lease = ok(staff.post(f"/api/v1/admin/tasks/{task.id}/claim"))["lease_token"]
        body = {"decision": decision, "reason_code": FIRST_REASON[decision], "expected_version": version, "task_id": str(task.id), "lease_token": lease, **extra}
        return staff.post(f"{ADMIN}/{kind}/{target_id}/decisions", body)

    # ---- looking ----

    def audits(self, action: str) -> int:
        return self.db.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.action == action)) or 0

    def events(self, topic: str) -> list[dict[str, Any]]:
        self.db.expire_all()
        return [dict(e.payload) for e in self.db.scalars(select(OutboxEvent).where(OutboxEvent.topic == topic).order_by(OutboxEvent.created_at))]


def make_world(session: Session, auth: support.FakeGoTrue, redis_fake: Any, monkeypatch: pytest.MonkeyPatch) -> World:
    template, storage = support.make_client(session, auth, redis_fake), photos.MediaStorage()
    factory = sessionmaker(bind=session.get_bind(), expire_on_commit=False)

    def own_session() -> Generator[Session, None, None]:
        with factory() as one:
            yield one

    template.app.dependency_overrides[get_session] = own_session  # type: ignore[attr-defined]
    template.app.dependency_overrides[get_storage] = lambda: storage  # type: ignore[attr-defined]
    # Scenes need more than a person may do in a minute or a day; the limits have tests of their own.
    monkeypatch.setattr(limits, "WRITES_MINUTE", abuse.Rule("community_writes_minute", 60, 10_000))
    monkeypatch.setattr(get_settings(), "community_private_creates_per_day", 1000)
    return World(template, session, auth, storage)


def at_once(*works: Callable[[], Any]) -> list[Any]:
    """Run these at the same moment, each in its own thread."""
    results: list[Any] = [None] * len(works)
    gate = threading.Barrier(len(works))

    def run(i: int) -> None:
        gate.wait()
        try:
            results[i] = works[i]()
        except Exception as error:  # noqa: BLE001  # the outcome is what the test checks
            results[i] = error

    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(works))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results


def later(**delta: int) -> str:
    return (datetime.now(UTC) + timedelta(**delta)).isoformat()
