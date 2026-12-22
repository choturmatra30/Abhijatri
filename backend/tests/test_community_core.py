"""Community phase 1: communities, membership, invitations, join requests, share links and blocks
(Docs/Backend/Community-Backend.md 5.3, 7.2, 7.8, 10)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import community_support as cs
import pytest
import test_auth as support
from community_support import ADMIN, World, later, ok, refused
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.community import limits, policy
from app.community import schemas as S
from app.community.communities import new_private_slug
from app.community.freshness import date_allowed, freshness, windows
from app.community.models import (
    Community,
    CommunityInvitation,
    CommunityJoinRequest,
    CommunityMembership,
)
from app.community.policy import Access, Actor
from app.config import get_settings
from app.errors import CATALOGUE, ApiError
from app.models import Sanction, Verification

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
_reset_limiter = support._reset_limiter  # noqa: SLF001


@pytest.fixture()
def world(auth_env: None, postgres_session: Session, fake: support.FakeGoTrue, redis_fake: Any, monkeypatch: pytest.MonkeyPatch) -> World:
    return cs.make_world(postgres_session, fake, redis_fake, monkeypatch)


# ---------------------------------------------------------------- pure rules


@pytest.mark.parametrize(("subject", "window"), [("WEATHER", 3), ("CROWD", 3), ("ROAD", 3), ("PRICE", 30), ("CLOSURE", 7), ("SAFETY", 7)])
def test_freshness_turns_stale_the_day_after_its_window(subject: str, window: int) -> None:
    today, limits_ = date(2026, 12, 20), windows(get_settings())
    assert freshness(subject, today - timedelta(days=window), today, limits_) == {"age_days": window, "stale": False, "stale_after_days": window}
    assert freshness(subject, today - timedelta(days=window + 1), today, limits_)["stale"] is True
    assert freshness(subject, today, today, limits_)["age_days"] == 0


def test_the_report_date_is_today_or_the_last_thirty_days() -> None:
    today = date(2026, 12, 20)
    assert date_allowed(today, today, 30) and date_allowed(today - timedelta(days=30), today, 30)
    assert not date_allowed(today + timedelta(days=1), today, 30) and not date_allowed(today - timedelta(days=31), today, 30)


def _membership(role: str, status: str, until: datetime | None = None) -> CommunityMembership:
    return CommunityMembership(community_id=uuid.uuid4(), user_id=uuid.uuid4(), role=role, status=status, muted_until=until)


@pytest.mark.parametrize(
    ("kind", "row", "expected"),
    [
        ("PRIVATE", ("OWNER", "ACTIVE"), ["read", "post", "moderate", "manage"]),
        ("PRIVATE", ("MODERATOR", "ACTIVE"), ["read", "post", "leave", "moderate"]),
        ("PRIVATE", ("MEMBER", "ACTIVE"), ["read", "post", "leave"]),
        ("PRIVATE", ("MEMBER", "MUTED"), ["read", "leave"]),
        ("PRIVATE", ("MODERATOR", "MUTED"), ["read", "leave"]),
        ("PRIVATE", ("MEMBER", "LEFT"), []),
        ("PRIVATE", ("MEMBER", "REMOVED"), []),
        ("PRIVATE", None, []),
        ("TOPIC", None, ["read", "join"]),
        ("TOPIC", ("MEMBER", "LEFT"), ["read", "join"]),
        ("TOPIC", ("MEMBER", "REMOVED"), ["read"]),
        ("TOPIC", ("MODERATOR", "ACTIVE"), ["read", "post", "leave", "moderate"]),
    ],
)
def test_the_permission_matrix(kind: str, row: tuple[str, str] | None, expected: list[str]) -> None:
    until = datetime.now(UTC) + timedelta(days=1) if row and row[1] == "MUTED" else None
    access = Access(Community(id=uuid.uuid4(), kind=kind, status="ACTIVE"), _membership(*row, until) if row else None)
    actor = Actor(SimpleNamespace(), uuid.uuid4(), "Nila", True, False, None)  # type: ignore[arg-type]
    assert policy.permissions(actor, access) == [f"community.{name}" for name in expected]
    outsider = Actor(SimpleNamespace(), uuid.uuid4(), "Nila", False, False, "superadmin")  # type: ignore[arg-type]
    assert "community.post" not in policy.permissions(outsider, access), "not verified"
    if row is None and kind == "PRIVATE":
        assert policy.permissions(outsider, access) == [], "a staff role opens nothing on member routes"


def test_a_mute_that_ran_out_no_longer_counts() -> None:
    at = datetime(2026, 12, 20, tzinfo=UTC)
    assert policy.effective_status(_membership("MEMBER", "MUTED", at), at) == "ACTIVE"
    assert policy.effective_status(_membership("MEMBER", "MUTED", at + timedelta(seconds=1)), at) == "MUTED"


def test_cursors_belong_to_one_list() -> None:
    moment, identifier = datetime.now(UTC), uuid.uuid4()
    cursor = S.encode_cursor("feed", moment, identifier)
    assert S.time_cursor(cursor, "feed") == (moment, identifier)
    for bad in (cursor[:-4], "!!!", "", S.encode_cursor("queue", moment, identifier), S.encode_cursor("feed", "2026-12-20", identifier), S.encode_cursor("feed", moment, "x")):
        with pytest.raises(ApiError) as caught:
            S.time_cursor(bad, "feed")
        assert caught.value.code == "INVALID_CURSOR"


def test_private_addresses_fit_the_column_and_differ() -> None:
    made = {new_private_slug() for _ in range(200)}
    assert len(made) == 200 and all(policy.SLUG.fullmatch(slug) and slug.startswith("p-") for slug in made)


def test_every_new_error_has_both_languages() -> None:
    codes = {
        "COMMUNITY_MEMBERSHIP_REQUIRED": 403, "COMMUNITY_MUTED": 403, "BLOCKED_BY_AUTHOR": 403, "COMMUNITY_FULL": 409, "PRIVATE_COMMUNITY_LIMIT": 409,
        "INVITATION_NOT_PENDING": 409, "FIELD_REPORT_DATE_INVALID": 422,
    }
    for code, status in codes.items():
        http, bangla, english = CATALOGUE[code]
        assert http == status and bangla.strip() and english.strip() and bangla != english


# ---------------------------------------------------------------- the gate


@pytest.mark.integration
def test_the_feature_flag_hides_every_route(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    owner, staff = world.person("owner"), world.superadmin()
    slug = world.private()
    monkeypatch.setattr(policy, "enabled", lambda: False)
    for person, path in ((owner, "/communities"), (owner, f"/communities/{slug}"), (owner, "/community-blocks"), (staff, f"{ADMIN}/queue")):
        refused(person.get(path), 404, "NOT_FOUND")
    refused(owner.post("/communities", {"name_en": "Hikers"}), 404, "NOT_FOUND")


@pytest.mark.integration
def test_visitors_must_sign_in_and_writes_need_the_csrf_token(world: World) -> None:
    assert world.template.get("/api/v1/communities").status_code == 401
    owner = world.person("owner")
    token = owner.browser.headers.pop("X-CSRF-Token")
    assert owner.post("/communities", {"name_en": "Hikers"}).status_code == 403
    owner.browser.headers["X-CSRF-Token"] = token
    made = owner.post("/communities", {"name_en": "Hikers"})
    assert made.status_code == 201 and made.headers["Cache-Control"] == "no-store"


# ---------------------------------------------------------------- creating and reading


@pytest.mark.integration
def test_creating_a_private_community(world: World) -> None:
    place = world.destination()
    made = ok(world.person("owner").post("/communities", {"name_bn": "  পাহাড়প্রেমী ", "description_en": "Weekend trips", "destination_id": str(place.id)}), 201)
    assert made["slug"].startswith("p-") and made["kind"] == "PRIVATE" and made["name_bn"] == "পাহাড়প্রেমী" and made["name_en"] is None
    assert made["destination"] == {"id": str(place.id), "name_bn": "সাজেক", "name_en": "Sajek"}
    assert made["member_count"] == 1 and made["version"] == 1 and made["pending_counts"] == {"queue": 0, "join_requests": 0}
    assert made["my_membership"] == {"role": "OWNER", "status": "ACTIVE", "muted_until": None}
    assert made["permissions"] == ["community.read", "community.post", "community.moderate", "community.manage"]
    assert made["moderators"] == [{"user_id": str(world.person("owner").uid), "display_name": "Owner", "role": "OWNER"}]
    assert world.audits("community.created") == 1


@pytest.mark.integration
@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "name_en"), ({"name_en": "ab"}, "name_en"), ({"name_en": "x" * 81}, "name_en"), ({"name_en": "Hikers", "description_en": "x" * 301}, "description_en"),
        ({"name_en": "Hikers", "destination_id": str(uuid.uuid4())}, "destination_id"), ({"name_en": "Hikers", "kind": "TOPIC"}, "kind"), ({"name_en": 5}, "name_en"),
    ],
)
def test_bad_community_details_are_named(world: World, body: dict[str, Any], field: str) -> None:
    refused(world.person("owner").post("/communities", body), 422, "VALIDATION_FAILED", field)


@pytest.mark.integration
def test_who_may_create_and_how_many(world: World) -> None:
    refused(world.person("guest", verified=False).post("/communities", {"name_en": "Hikers"}), 403, "VERIFICATION_REQUIRED")
    owner = world.person("owner")
    for i in range(3):
        world.private(name=f"Group {i}")
    refused(owner.post("/communities", {"name_en": "Fourth"}), 409, "PRIVATE_COMMUNITY_LIMIT")
    first = ok(owner.get("/communities", mine=True))["items"][0]
    ok(owner.post(f"/communities/{first['slug']}/archive", {"expected_version": 1, "reason_code": "inactive"}))
    world.private(name="Fourth")  # an archived one no longer counts
    limited = world.person("limited")
    world.db.add(Sanction(user_id=limited.uid, kind="posting_restriction", reason_code="spam", state="active", starts_at=datetime.now(UTC), ends_at=datetime.now(UTC) + timedelta(days=7), created_by=owner.uid))
    world.db.commit()
    refused(limited.post("/communities", {"name_en": "Hikers"}), 403, "ACCOUNT_RESTRICTED")


@pytest.mark.integration
def test_one_private_community_a_day_and_mistakes_do_not_count(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "community_private_creates_per_day", 1)
    owner, key = world.person("owner"), str(uuid.uuid4())
    for _ in range(3):
        refused(owner.post("/communities", {"name_en": "x"}), 422, "VALIDATION_FAILED")
    first = owner.post("/communities", {"name_en": "Hikers"}, key)
    again = owner.post("/communities", {"name_en": "Hikers"}, key)
    assert ok(first, 201) == ok(again, 201) and again.headers["Idempotent-Replayed"] == "true"
    limited = owner.post("/communities", {"name_en": "Second"})
    refused(limited, 429, "RATE_LIMITED")
    assert int(limited.headers["Retry-After"]) > 0
    refused(owner.post("/communities", {"name_en": "Other"}, key), 409, "IDEMPOTENCY_KEY_REUSED")


@pytest.mark.integration
def test_writes_are_limited_per_minute(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import abuse

    monkeypatch.setattr(limits, "WRITES_MINUTE", abuse.Rule("community_writes_minute", 60, 30))
    owner, other = world.person("owner"), world.person("nila")
    answers = [owner.post("/community-blocks", {"user_id": str(other.uid)}).status_code for _ in range(31)]
    assert answers == [200] * 30 + [429]
    ok(other.post("/community-blocks", {"user_id": str(owner.uid)}))  # everyone has their own allowance


@pytest.mark.integration
def test_the_list_shows_open_ones_and_only_your_private_ones(world: World) -> None:
    place = world.destination()
    world.open("solo-travel", name_bn="একা ভ্রমণ")
    world.open("sajek-valley", kind="DESTINATION", destination_id=str(place.id))
    world.open("budget-trips")
    slug = world.private()
    owner, nila = world.person("owner"), world.person("nila", verified=False)
    seen = [c["slug"] for c in ok(nila.get("/communities"))["items"]]
    assert seen == ["budget-trips", "sajek-valley", "solo-travel"], "open ones by name; no trace of the private one"
    assert [c["slug"] for c in ok(owner.get("/communities"))["items"]] == [*seen, slug]
    assert [c["slug"] for c in ok(owner.get("/communities", mine=True))["items"]] == [slug]
    assert [c["slug"] for c in ok(nila.get("/communities", q="একা"))["items"]] == ["solo-travel"]
    assert [c["slug"] for c in ok(nila.get("/communities", q="%%"))["items"]] == [], "wildcards are plain text"
    assert [c["slug"] for c in ok(nila.get("/communities", destination_id=str(place.id)))["items"]] == ["sajek-valley"]
    assert [c["slug"] for c in ok(owner.get("/communities", kind="PRIVATE"))["items"]] == [slug]
    refused(nila.get("/communities", q="a"), 422, "VALIDATION_FAILED", "q")
    walked, after = [], None
    for _ in range(4):
        page = ok(owner.get("/communities", limit=1, after=after))
        walked += [c["slug"] for c in page["items"]]
        after = page["next_cursor"]
    assert walked == [*seen, slug] and after is None
    refused(owner.get("/communities", mine=True, after=ok(owner.get("/communities", limit=1))["next_cursor"]), 422, "INVALID_CURSOR")


@pytest.mark.integration
def test_staff_open_communities_with_their_own_rules(world: World) -> None:
    root, place = world.superadmin(), world.destination()
    body = {"kind": "DESTINATION", "slug": "sajek-valley", "name_en": "Sajek", "destination_id": str(place.id)}
    made = ok(root.post(f"{ADMIN}/communities", body), 201)
    assert made["my_membership"] is None and made["moderators"] == []
    for change, field in (
        ({"slug": "p-something"}, "slug"), ({"slug": "new"}, "slug"), ({"slug": "Sajek Two"}, "slug"), ({"slug": "x"}, "slug"),
        ({"destination_id": None, "slug": "nowhere"}, "destination_id"), ({"kind": "TOPIC", "slug": "topic-one"}, "destination_id"),
    ):
        refused(root.post(f"{ADMIN}/communities", body | change), 422, "VALIDATION_FAILED", field)
    refused(root.post(f"{ADMIN}/communities", body | {"slug": "sajek-two"}), 409, "EDIT_CONFLICT", "destination_id")
    refused(root.post(f"{ADMIN}/communities", {"kind": "TOPIC", "slug": "sajek-valley", "name_en": "Copy"}), 409, "EDIT_CONFLICT", "slug")
    assert world.moderator().post(f"{ADMIN}/communities", body).status_code == 403
    assert world.person("nila").post(f"{ADMIN}/communities", body).status_code == 404
    refused(world.person("oldlogin", role="superadmin", auth_age=3600).post(f"{ADMIN}/communities", body), 403, "REAUTH_REQUIRED")


# ---------------------------------------------------------------- joining and leaving


@pytest.mark.integration
def test_joining_and_leaving_an_open_community(world: World) -> None:
    slug, nila = world.open(), world.person("nila")
    refused(world.person("guest", verified=False).post(f"/communities/{slug}/membership"), 403, "VERIFICATION_REQUIRED")
    refused(nila.post(f"/communities/{slug}/membership/leave"), 403, "COMMUNITY_MEMBERSHIP_REQUIRED")
    joined = ok(nila.post(f"/communities/{slug}/membership"))
    assert joined["my_membership"]["role"] == "MEMBER" and joined["member_count"] == 1
    refused(nila.post(f"/communities/{slug}/membership"), 409, "ALREADY_MEMBER")
    world.trust(slug, "nila", 2)
    assert ok(nila.post(f"/communities/{slug}/membership/leave")) == {"left": True}
    assert ok(nila.get(f"/communities/{slug}"))["my_membership"] is None, "still readable"
    ok(nila.post(f"/communities/{slug}/membership"))
    assert world.member(slug, "nila").published_posts == 2, "coming back keeps the record"
    for missing in ("nowhere", "p-0000000000", "A%20B"):
        refused(nila.post(f"/communities/{missing}/membership"), 404, "NOT_FOUND")


@pytest.mark.integration
def test_leaving_does_not_end_a_mute_and_a_removed_member_stays_out(world: World) -> None:
    """Corrections 6 and D-05."""
    slug = world.open("solo-travel", "nila", "mod")
    world.add(slug, "mod", role="MODERATOR")
    nila = world.person("nila")
    ok(world.decide(slug, "mod", "MEMBERSHIP", nila.uid, "MUTE", 1, muted_until=later(days=2)))
    ok(nila.post(f"/communities/{slug}/membership/leave"))
    back = ok(nila.post(f"/communities/{slug}/membership"))
    assert back["my_membership"]["status"] == "MUTED" and back["my_membership"]["muted_until"]
    refused(world.post(slug, "nila"), 403, "COMMUNITY_MUTED")
    row = world.member(slug, "nila")
    row.status, row.muted_until = "LEFT", datetime.now(UTC) - timedelta(minutes=1)
    world.db.commit()
    assert ok(nila.post(f"/communities/{slug}/membership"))["my_membership"]["status"] == "ACTIVE", "the mute had run out"
    ok(world.decide(slug, "mod", "MEMBERSHIP", nila.uid, "REMOVE_MEMBER", world.member(slug, "nila").version))
    refused(nila.post(f"/communities/{slug}/membership"), 403, "FORBIDDEN")


@pytest.mark.integration
def test_the_owner_cannot_just_leave_and_private_ones_have_no_join_button(world: World) -> None:
    slug = world.private("owner", "nila")
    refused(world.person("owner").post(f"/communities/{slug}/membership/leave"), 409, "OWNER_MUST_TRANSFER")
    for name in ("nila", "stranger"):
        refused(world.person(name).post(f"/communities/{slug}/membership"), 404, "NOT_FOUND")
    ok(world.person("nila").post(f"/communities/{slug}/membership/leave"))
    refused(world.person("nila").get(f"/communities/{slug}"), 404, "NOT_FOUND")


@pytest.mark.integration
def test_the_member_list(world: World) -> None:
    slug = world.private("owner", "nila", "mitu")
    world.add(slug, "mod", role="MODERATOR")
    ok(world.decide(slug, "owner", "MEMBERSHIP", world.person("mitu").uid, "MUTE", 1, muted_until=later(days=1)))
    plain = ok(world.person("nila").get(f"/communities/{slug}/members"))["items"]
    assert [m["display_name"] for m in plain][:2] == ["Owner", "Mod"]
    assert all(m["status"] is None and m["muted_until"] is None and m["version"] is None for m in plain), "a mute is not public"
    full = ok(world.person("mod").get(f"/communities/{slug}/members", status="MUTED"))["items"]
    assert [m["display_name"] for m in full] == ["Mitu"] and full[0]["muted_until"]
    refused(world.person("nila").get(f"/communities/{slug}/members", status="MUTED"), 403, "FORBIDDEN")
    page = ok(world.person("owner").get(f"/communities/{slug}/members", limit=3))
    rest = ok(world.person("owner").get(f"/communities/{slug}/members", limit=3, after=page["next_cursor"]))
    assert len({m["user_id"] for m in page["items"] + rest["items"]}) == 4 and rest["next_cursor"] is None
    open_slug = world.open("solo-travel", "nila", "mod")
    refused(world.person("nila").get(f"/communities/{open_slug}/members"), 403, "FORBIDDEN")  # D-12
    world.add(open_slug, "mod", role="MODERATOR")
    assert len(ok(world.person("mod").get(f"/communities/{open_slug}/members"))["items"]) == 2


# ---------------------------------------------------------------- invitations


@pytest.mark.integration
def test_an_invitation_from_sending_to_accepting(world: World) -> None:
    slug, lobby = world.private(), world.open("solo-travel", "owner", "nila")
    world.published(lobby, "nila")  # so the owner has met this person in public
    owner, nila = world.person("owner"), world.person("nila")
    sent = ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(nila.uid)}), 201)
    assert sent["status"] == "PENDING" and sent["invitee"]["display_name"] == "Nila" and sent["invited_by"] == "Owner"
    again = ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(nila.uid)}))
    assert again["id"] == sent["id"], "a second click finds the first invitation"
    assert world.events("community.invitation_received") == [{"user_id": str(nila.uid)}], "no name of the community in a notice"
    refused(nila.get(f"/communities/{slug}"), 404, "NOT_FOUND")
    mine = ok(nila.get("/community-invitations"))["items"]
    assert [i["id"] for i in mine] == [sent["id"]] and "invitee" not in mine[0] and mine[0]["community"]["slug"] == slug
    for path in ("accept", "decline"):
        refused(world.person("stranger").post(f"/community-invitations/{sent['id']}/{path}"), 404, "NOT_FOUND")
    assert ok(nila.post(f"/community-invitations/{sent['id']}/accept"))["my_membership"]["role"] == "MEMBER"
    ok(nila.get(f"/communities/{slug}"))
    refused(nila.post(f"/community-invitations/{sent['id']}/accept"), 409, "INVITATION_NOT_PENDING")
    refused(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(nila.uid)}), 409, "ALREADY_MEMBER")


@pytest.mark.integration
def test_an_invitation_reveals_nothing_about_accounts(world: World) -> None:
    """Correction 12 and CD-2: unknown, unverified, blocked and never-met people all get the same answer."""
    slug, lobby = world.private(), world.open("solo-travel", "owner", "nila", "mitu")
    owner, nila = world.person("owner"), world.person("nila")
    guest, hidden = world.person("guest", verified=False), world.person("hidden")
    world.published(lobby, "nila")
    ok(nila.post("/community-blocks", {"user_id": str(owner.uid)}))
    answers = [refused(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(i)}), 409, "INVITATION_NOT_ALLOWED") for i in (uuid.uuid4(), guest.uid, hidden.uid, nila.uid, world.person("mitu").uid)]
    for answer in answers:
        answer.pop("request_id", None)
    assert all(a == answers[0] for a in answers)
    refused(owner.post(f"/communities/{lobby}/invitations", {"invitee_user_id": str(nila.uid)}), 403, "FORBIDDEN")


@pytest.mark.integration
def test_who_counts_as_met(world: World) -> None:
    shared, target = world.private("owner", "nila", name="Old group"), world.private(name="New group")
    owner = world.person("owner")
    ok(owner.post(f"/communities/{target}/invitations", {"invitee_user_id": str(world.person("nila").uid)}), 201)  # same member list
    other = world.private("someone", "mitu", name="Their group")
    world.published(other, "mitu")
    refused(owner.post(f"/communities/{target}/invitations", {"invitee_user_id": str(world.person("mitu").uid)}), 409, "INVITATION_NOT_ALLOWED")
    lobby = world.open("solo-travel", "rafi", "owner")
    post = world.published(lobby, "owner")
    refused(owner.post(f"/communities/{target}/invitations", {"invitee_user_id": str(world.person("rafi").uid)}), 409, "INVITATION_NOT_ALLOWED")
    ok(world.reply(post["id"], "rafi"), 201)
    ok(owner.post(f"/communities/{target}/invitations", {"invitee_user_id": str(world.person("rafi").uid)}), 201)
    assert shared


@pytest.mark.integration
def test_declining_revoking_expiring_and_a_late_block(world: World) -> None:
    world.private("owner", "nila", "mitu", "rafi", "sumi", name="Old group")
    slug = world.private(name="New group")
    owner = world.person("owner")
    ids = {n: ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(world.person(n).uid)}), 201)["id"] for n in ("nila", "mitu", "rafi", "sumi")}
    assert ok(world.person("nila").post(f"/community-invitations/{ids['nila']}/decline"))["status"] == "DECLINED"
    assert ok(owner.post(f"/community-invitations/{ids['mitu']}/revoke"))["status"] == "REVOKED"
    refused(world.person("mitu").post(f"/community-invitations/{ids['mitu']}/accept"), 409, "INVITATION_NOT_PENDING")
    refused(world.person("rafi").post(f"/community-invitations/{ids['rafi']}/revoke"), 404, "NOT_FOUND")
    row = world.db.get(CommunityInvitation, uuid.UUID(ids["rafi"]))
    assert row is not None and (row.expires_at - row.created_at) == timedelta(days=14)
    row.created_at, row.expires_at = row.created_at - timedelta(days=15), datetime.now(UTC) - timedelta(minutes=1)
    world.db.commit()
    refused(world.person("rafi").post(f"/community-invitations/{ids['rafi']}/accept"), 409, "INVITATION_NOT_PENDING")
    assert ok(world.person("rafi").get("/community-invitations"))["items"] == []
    assert ok(world.person("rafi").get("/community-invitations", status="EXPIRED"))["items"][0]["status"] == "EXPIRED"
    fresh = ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(world.person("rafi").uid)}), 201)
    assert fresh["id"] != ids["rafi"], "an expired one makes room for a new one"
    ok(world.person("sumi").post("/community-blocks", {"user_id": str(owner.uid)}))
    refused(world.person("sumi").post(f"/community-invitations/{ids['sumi']}/accept"), 409, "INVITATION_NOT_ALLOWED")
    assert [i["invitee"]["display_name"] for i in ok(owner.get(f"/communities/{slug}/invitations"))["items"]] == ["Rafi", "Sumi"]


@pytest.mark.integration
def test_a_full_community_takes_nobody_else(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.private("owner", "nila", "mitu", name="Old group")
    slug = world.private(name="New group")
    owner = world.person("owner")
    invite = ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(world.person("nila").uid)}), 201)
    world.add(slug, "rafi")
    monkeypatch.setattr(get_settings(), "community_private_members_max", 2)
    refused(world.person("nila").post(f"/community-invitations/{invite['id']}/accept"), 409, "COMMUNITY_FULL")
    refused(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(world.person("mitu").uid)}), 409, "COMMUNITY_FULL")


# ---------------------------------------------------------------- share link and join requests


@pytest.mark.integration
def test_the_share_link_is_shown_once_and_never_stored(world: World) -> None:
    """Correction 2: not in the community row, the replay table, the audit log or the outbox."""
    slug = world.private("owner", "nila")
    refused(world.person("nila").post(f"/communities/{slug}/share-link"), 403, "FORBIDDEN")
    key = str(uuid.uuid4())
    first = ok(world.person("owner").post(f"/communities/{slug}/share-link", {}, key), 201)["share_token"]
    second = ok(world.person("owner").post(f"/communities/{slug}/share-link", {}, key), 201)["share_token"]
    assert first != second, "repeating makes a new link instead of replaying the old one"
    for table in world.db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")):
        for token in (first, second):
            found = world.db.scalar(text(f'SELECT count(*) FROM "{table}" t WHERE t::text LIKE :token'), {"token": f"%{token}%"})
            assert found == 0, f"the token is readable in {table}"


@pytest.mark.integration
def test_a_join_request_through_the_link(world: World) -> None:
    slug = world.private()
    owner, nila = world.person("owner"), world.person("nila")
    old = ok(owner.post(f"/communities/{slug}/share-link"), 201)["share_token"]
    token = ok(owner.post(f"/communities/{slug}/share-link"), 201)["share_token"]
    wrong = refused(nila.post(f"/communities/{slug}/join-requests", {"share_token": old}), 404, "NOT_FOUND")
    missing = refused(nila.post("/communities/p-aaaaaaaaaa/join-requests", {"share_token": token}), 404, "NOT_FOUND")
    assert wrong["message"] == missing["message"]
    refused(world.person("guest", verified=False).post(f"/communities/{slug}/join-requests", {"share_token": token}), 403, "VERIFICATION_REQUIRED")
    sent = ok(nila.post(f"/communities/{slug}/join-requests", {"share_token": token, "message": "We met in Sajek"}), 201)
    assert ok(nila.post(f"/communities/{slug}/join-requests", {"share_token": token})) == sent
    assert ok(nila.get("/community-join-requests/mine"))["items"][0]["community"] is None, "nothing is named before approval"
    listed = ok(owner.get(f"/communities/{slug}/join-requests"))["items"]
    assert [(r["user"]["display_name"], r["message"]) for r in listed] == [("Nila", "We met in Sajek")]
    body = {"decision": "APPROVE_JOIN", "reason_code": "known-member"}
    refused(nila.post(f"/community-join-requests/{sent['id']}/decisions", body), 404, "NOT_FOUND")
    refused(owner.post(f"/community-join-requests/{sent['id']}/decisions", body | {"reason_code": "spam"}), 422, "VALIDATION_FAILED", "reason_code")
    assert ok(owner.post(f"/community-join-requests/{sent['id']}/decisions", body))["status"] == "APPROVED"
    refused(owner.post(f"/community-join-requests/{sent['id']}/decisions", body), 409, "INVALID_TRANSITION")
    assert ok(nila.get("/community-join-requests/mine"))["items"][0]["community"]["slug"] == slug
    assert world.events("community.join_request_decided") == [{"user_id": str(nila.uid), "outcome": "APPROVED", "slug": slug}]
    refused(nila.post(f"/communities/{slug}/join-requests", {"share_token": token}), 409, "ALREADY_MEMBER")


@pytest.mark.integration
def test_rejected_withdrawn_and_returning_people(world: World) -> None:
    slug = world.private()
    owner, nila = world.person("owner"), world.person("nila")
    token = ok(owner.post(f"/communities/{slug}/share-link"), 201)["share_token"]
    ask = lambda who: ok(who.post(f"/communities/{slug}/join-requests", {"share_token": token}), 201)["id"]  # noqa: E731
    first = ask(nila)
    refused(owner.post(f"/community-join-requests/{first}/withdraw"), 404, "NOT_FOUND")
    assert ok(nila.post(f"/community-join-requests/{first}/withdraw"))["status"] == "WITHDRAWN"
    second = ask(nila)
    ok(owner.post(f"/community-join-requests/{second}/decisions", {"decision": "REJECT_JOIN", "reason_code": "not-known"}))
    assert world.events("community.join_request_decided") == [{"user_id": str(nila.uid), "outcome": "REJECTED"}], "no address after a refusal"
    third = ask(nila)
    ok(owner.post(f"/community-join-requests/{third}/decisions", {"decision": "APPROVE_JOIN", "reason_code": "known-member"}))
    ok(world.decide(slug, "owner", "MEMBERSHIP", nila.uid, "REMOVE_MEMBER", world.member(slug, "nila").version))
    fourth = ask(nila)  # D-05: only a moderator can let a removed person back in
    ok(owner.post(f"/community-join-requests/{fourth}/decisions", {"decision": "APPROVE_JOIN", "reason_code": "known-member"}))
    assert world.member(slug, "nila").status == "ACTIVE"


@pytest.mark.integration
def test_guessing_share_tokens_is_stopped(world: World) -> None:
    slug = world.private()
    token = ok(world.person("owner").post(f"/communities/{slug}/share-link"), 201)["share_token"]
    nila = world.person("nila")
    answers = [nila.post(f"/communities/{slug}/join-requests", {"share_token": "x" * 43}).status_code for _ in range(11)]
    assert answers == [404] * 10 + [429]
    refused(nila.post(f"/communities/{slug}/join-requests", {"share_token": token}), 429, "RATE_LIMITED")
    ok(world.person("mitu").post(f"/communities/{slug}/join-requests", {"share_token": token}), 201)


@pytest.mark.integration
def test_one_way_in_closes_the_other(world: World) -> None:
    """Correction 24."""
    world.private("owner", "nila", "mitu", name="Old group")
    slug = world.private(name="New group")
    owner, nila, mitu = (world.person(n) for n in ("owner", "nila", "mitu"))
    token = ok(owner.post(f"/communities/{slug}/share-link"), 201)["share_token"]
    request = {n.name: ok(n.post(f"/communities/{slug}/join-requests", {"share_token": token}), 201)["id"] for n in (nila, mitu)}
    invite = {n.name: ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(n.uid)}), 201)["id"] for n in (nila, mitu)}
    ok(nila.post(f"/community-invitations/{invite['nila']}/accept"))
    ok(owner.post(f"/community-join-requests/{request['mitu']}/decisions", {"decision": "APPROVE_JOIN", "reason_code": "known-member"}))
    world.db.expire_all()
    assert world.db.get(CommunityJoinRequest, uuid.UUID(request["nila"])).status == "WITHDRAWN"  # type: ignore[union-attr]
    assert world.db.get(CommunityInvitation, uuid.UUID(invite["mitu"])).status == "ACCEPTED"  # type: ignore[union-attr]


# ---------------------------------------------------------------- running a community


@pytest.mark.integration
def test_the_owner_chooses_moderators(world: World) -> None:
    slug = world.private("owner", "nila", "mitu")
    owner = world.person("owner")
    nila, mitu = str(world.person("nila").uid), str(world.person("mitu").uid)
    made = ok(owner.put(f"/communities/{slug}/moderators", {"moderator_user_ids": [nila], "expected_version": 1}))
    assert [m["display_name"] for m in made["moderators"]] == ["Owner", "Nila"] and made["version"] == 2
    refused(owner.put(f"/communities/{slug}/moderators", {"moderator_user_ids": [mitu], "expected_version": 1}), 409, "EDIT_CONFLICT")
    for bad in (str(owner.uid), str(uuid.uuid4()), str(world.person("stranger").uid)):
        refused(owner.put(f"/communities/{slug}/moderators", {"moderator_user_ids": [bad], "expected_version": 2}), 422, "VALIDATION_FAILED", "moderator_user_ids")
    swapped = ok(owner.put(f"/communities/{slug}/moderators", {"moderator_user_ids": [mitu], "expected_version": 2}))
    assert [m["display_name"] for m in swapped["moderators"]] == ["Owner", "Mitu"] and world.member(slug, "nila").role == "MEMBER"
    refused(world.person("mitu").put(f"/communities/{slug}/moderators", {"moderator_user_ids": [], "expected_version": 3}), 403, "FORBIDDEN")


@pytest.mark.integration
def test_handing_over_ownership(world: World) -> None:
    """Correction 11: the limit of three holds for the receiver too."""
    slug = world.private("owner", "nila", "mitu")
    owner, nila = world.person("owner"), world.person("nila")
    path = f"/communities/{slug}/owner-transfer"
    refused(owner.post(path, {"new_owner_user_id": str(owner.uid), "expected_version": 1}), 422, "VALIDATION_FAILED", "new_owner_user_id")
    refused(owner.post(path, {"new_owner_user_id": str(world.person("stranger").uid), "expected_version": 1}), 409, "INVITATION_NOT_ALLOWED")
    for i in range(3):
        world.private("nila", name=f"Nila {i}")
    refused(owner.post(path, {"new_owner_user_id": str(nila.uid), "expected_version": 1}), 409, "PRIVATE_COMMUNITY_LIMIT")
    world.db.execute(Verification.__table__.update().where(Verification.user_id == world.person("mitu").uid).values(status="REVOKED", revoked_at=datetime.now(UTC)))  # type: ignore[attr-defined]
    world.db.commit()
    refused(owner.post(path, {"new_owner_user_id": str(world.person("mitu").uid), "expected_version": 1}), 409, "INVITATION_NOT_ALLOWED")
    world.add(slug, "rafi")
    done = ok(owner.post(path, {"new_owner_user_id": str(world.person("rafi").uid), "expected_version": 1}))
    assert done["my_membership"]["role"] == "MODERATOR" and "community.manage" not in done["permissions"]
    assert world.member(slug, "rafi").role == "OWNER"
    ok(owner.post(f"/communities/{slug}/membership/leave"))


@pytest.mark.integration
def test_archiving_makes_everything_read_only(world: World) -> None:
    world.private("owner", "rafi", name="Old group")
    slug = world.private("owner", "nila", name="New group")
    owner, nila = world.person("owner"), world.person("nila")
    post = world.published(slug, "nila")
    token = ok(owner.post(f"/communities/{slug}/share-link"), 201)["share_token"]
    request = ok(world.person("mitu").post(f"/communities/{slug}/join-requests", {"share_token": token}), 201)
    invite = ok(owner.post(f"/communities/{slug}/invitations", {"invitee_user_id": str(world.person("rafi").uid)}), 201)
    version = ok(owner.get(f"/communities/{slug}"))["version"]
    refused(nila.post(f"/communities/{slug}/archive", {"expected_version": version, "reason_code": "inactive"}), 403, "FORBIDDEN")
    refused(owner.post(f"/communities/{slug}/archive", {"expected_version": version, "reason_code": "bored"}), 422, "VALIDATION_FAILED", "reason_code")
    done = ok(owner.post(f"/communities/{slug}/archive", {"expected_version": version, "reason_code": "inactive"}))
    assert done["status"] == "ARCHIVED" and "community.post" not in done["permissions"]
    assert ok(nila.get(f"/community-posts/{post['id']}"))["title"] == post["title"], "members can still read"
    refused(world.post(slug, "nila"), 409, "INVALID_TRANSITION")
    refused(world.reply(post["id"], "owner"), 409, "INVALID_TRANSITION")
    refused(world.person("rafi").post(f"/community-invitations/{invite['id']}/accept"), 409, "INVITATION_NOT_PENDING")
    refused(world.person("sumi").post(f"/communities/{slug}/join-requests", {"share_token": token}), 404, "NOT_FOUND")
    assert ok(world.person("mitu").get("/community-join-requests/mine"))["items"][0] | {"created_at": None} == {"id": request["id"], "status": "REJECTED", "created_at": None, "community": None}
    assert slug not in [c["slug"] for c in ok(nila.get("/communities"))["items"]] and slug in [c["slug"] for c in ok(nila.get("/communities", mine=True))["items"]]
    refused(owner.post(f"/communities/{slug}/share-link"), 409, "INVALID_TRANSITION")
    ok(nila.post(f"/community-posts/{post['id']}/withdraw", {"expected_version": 1}))  # correction 19


@pytest.mark.integration
def test_superadmins_run_open_communities_and_can_rescue_private_ones(world: World) -> None:
    root, slug = world.superadmin(), world.open("solo-travel", "nila")
    community = world.community(slug)
    body = {"moderator_user_ids": [str(world.person("nila").uid)], "expected_version": community.version}
    assert world.moderator().put(f"{ADMIN}/communities/{community.id}/moderators", body).status_code == 403
    assert [m["role"] for m in ok(root.put(f"{ADMIN}/communities/{community.id}/moderators", body))["moderators"]] == ["MODERATOR"]
    refused(root.post(f"{ADMIN}/communities/{community.id}/owner-transfer", {"new_owner_user_id": str(world.person("nila").uid), "expected_version": 2}), 409, "INVALID_TRANSITION")
    private = world.community(world.private("owner", "mitu"))
    refused(root.put(f"{ADMIN}/communities/{private.id}/moderators", {"moderator_user_ids": [], "expected_version": 1}), 409, "INVALID_TRANSITION")
    ok(root.post(f"{ADMIN}/communities/{private.id}/owner-transfer", {"new_owner_user_id": str(world.person("mitu").uid), "expected_version": 1}))
    assert world.member(private.slug, "mitu").role == "OWNER"
    listed = ok(root.get(f"{ADMIN}/communities", kind="PRIVATE"))["items"]
    assert [(c["slug"], c["owner"]["display_name"]) for c in listed] == [(private.slug, "Mitu")]
    ok(root.post(f"{ADMIN}/communities/{community.id}/archive", {"expected_version": 2, "reason_code": "inactive"}))
    assert ok(root.get(f"{ADMIN}/communities", status="ARCHIVED"))["items"][0]["slug"] == slug


# ---------------------------------------------------------------- blocks


@pytest.mark.integration
def test_blocks_are_shared_with_tours_and_can_be_undone(world: World) -> None:
    owner, nila = world.person("owner"), world.person("nila")
    refused(owner.post("/community-blocks", {"user_id": str(owner.uid)}), 404, "NOT_FOUND")
    refused(owner.post("/community-blocks", {"user_id": str(uuid.uuid4())}), 404, "NOT_FOUND")
    refused(world.person("guest", verified=False).post("/community-blocks", {"user_id": str(nila.uid)}), 403, "VERIFICATION_REQUIRED")
    assert ok(owner.post("/community-blocks", {"user_id": str(nila.uid)})) == {"blocked": True} == ok(owner.post("/community-blocks", {"user_id": str(nila.uid)}))
    assert [b["display_name"] for b in ok(owner.get("/community-blocks"))["items"]] == ["Nila"]
    assert ok(nila.get("/community-blocks"))["items"] == [], "nobody is told who blocked them"
    from app.tours.models import UserBlock

    assert world.db.get(UserBlock, (owner.uid, nila.uid)) is not None
    assert ok(owner.post(f"/community-blocks/{nila.uid}/remove")) == {"blocked": False} == ok(owner.post(f"/community-blocks/{nila.uid}/remove"))
    assert ok(owner.get("/community-blocks"))["items"] == []


# ---------------------------------------------------------------- database guards


@pytest.mark.integration
def test_the_database_refuses_what_the_code_should_never_do(world: World) -> None:
    from sqlalchemy.exc import DBAPIError

    slug = world.private("owner", "nila")
    community = world.community(slug)
    ok(world.decide(slug, "owner", "MEMBERSHIP", world.person("nila").uid, "MUTE", 1, muted_until=later(days=1)))
    for statement in (
        f"UPDATE community_memberships SET role = 'OWNER' WHERE community_id = '{community.id}'",
        "UPDATE community_moderation_actions SET reason_code = 'x'",
        "DELETE FROM community_moderation_actions",
        "TRUNCATE community_moderation_actions",
        "UPDATE community_memberships SET muted_until = NULL WHERE status = 'MUTED'",
        "UPDATE communities SET slug = 'Bad Slug'",
        f"DELETE FROM communities WHERE id = '{community.id}'",
    ):
        with pytest.raises(DBAPIError):
            world.db.execute(text(statement))
        world.db.rollback()


@pytest.mark.integration
def test_answers_never_carry_contact_details(world: World) -> None:
    slug = world.private("owner", "nila")
    post = world.published(slug, "nila")
    ok(world.reply(post["id"], "owner"), 201)
    pages = [ok(world.person("owner").get(p)) for p in (f"/communities/{slug}", f"/communities/{slug}/members", f"/communities/{slug}/posts", f"/community-posts/{post['id']}/replies", "/communities")]
    assert "@example.com" not in json.dumps(pages)
    assert world.db.scalar(select(Community.share_token_digest).where(Community.slug == slug)) is None
