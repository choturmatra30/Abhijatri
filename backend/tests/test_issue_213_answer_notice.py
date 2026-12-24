"""#213: the asker is told once that their question got its first reply. Off unless FEATURE_FLAGS lists it (CD-4)."""

from __future__ import annotations

from typing import Any

import community_support as cs
import pytest
import test_auth as support
import test_community_background as background
from community_support import World, ok
from sqlalchemy.orm import Session

from app.community.replies import ANSWER_NOTICE
from app.config import get_settings
from app.notify import worker

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
_reset_limiter = support._reset_limiter  # noqa: SLF001
TOPIC = "community.question_answered"
pytestmark = pytest.mark.integration


@pytest.fixture()
def world(auth_env: None, postgres_session: Session, fake: support.FakeGoTrue, redis_fake: Any, monkeypatch: pytest.MonkeyPatch) -> World:
    return cs.make_world(postgres_session, fake, redis_fake, monkeypatch)


@pytest.fixture()
def switched_on(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FEATURE_FLAGS", ",".join([*get_settings().enabled_features, ANSWER_NOTICE]))
    get_settings.cache_clear()


def test_off_by_default(world: World) -> None:
    assert ANSWER_NOTICE not in get_settings().enabled_features
    slug = world.private("owner", "nila")
    question = world.published(slug, "nila", kind="QUESTION")
    ok(world.reply(question["id"], "owner"), 201)
    assert world.events(TOPIC) == []


def test_only_the_first_reply_by_somebody_else_is_announced(world: World, switched_on: None) -> None:
    slug = world.private("owner", "nila", "mitu", name="Secret honeymoon")
    question = world.published(slug, "nila", kind="QUESTION", title="My hidden words")
    ok(world.reply(question["id"], "nila", "One more detail about my question."), 201)
    assert world.events(TOPIC) == [], "the asker's own reply is no answer"
    first = ok(world.reply(question["id"], "owner"), 201)
    ok(world.reply(question["id"], "mitu"), 201)
    ok(world.person("owner").post(f"/community-replies/{first['id']}/withdraw", {"expected_version": 1}))
    ok(world.reply(question["id"], "owner", "A better answer than before."), 201)
    asker = world.person("nila")
    assert world.events(TOPIC) == [{"user_id": str(asker.uid), "post_id": question["id"]}]

    sessions = background.factory(world)
    for event_id in worker.claim_events(sessions):
        worker.process_event(sessions, event_id)
    world.db.expire_all()
    notices = [n for n in ok(asker.get("/notifications"))["items"] if n["kind"] == TOPIC]
    assert len(notices) == 1
    assert f"/communities/posts/{question['id']}" in str(notices[0]) and "Your question got an answer" in str(notices[0])
    assert "hidden words" not in str(notices[0]) and "honeymoon" not in str(notices[0]), "never the title or a private name (CD-4)"
    assert not [n for n in ok(world.person("mitu").get("/notifications"))["items"] if n["kind"] == TOPIC]


def test_other_posts_and_people_who_left_get_nothing(world: World, switched_on: None) -> None:
    slug = world.private("owner", "nila")
    tip, question = world.published(slug, "nila", kind="TIP"), world.published(slug, "nila", kind="QUESTION")
    ok(world.reply(tip["id"], "owner"), 201)
    world.member(slug, "nila").status = "LEFT"
    world.db.commit()
    ok(world.reply(question["id"], "owner"), 201)
    assert world.events(TOPIC) == []


def test_two_first_replies_at_once_make_one_notice(world: World, switched_on: None) -> None:
    slug = world.private("owner", "nila", "mitu")
    question = world.published(slug, "nila", kind="QUESTION")
    for name in ("owner", "mitu"):
        world.person(name)
    answers = cs.at_once(lambda: world.reply(question["id"], "owner"), lambda: world.reply(question["id"], "mitu"))
    assert [a.status_code for a in answers] == [201, 201]
    assert len(world.events(TOPIC)) == 1
