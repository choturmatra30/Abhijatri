"""#271: a burst of requests larger than the database pool waits its turn; it never times out waiting for itself."""

import asyncio
from collections.abc import Generator
from typing import Any

import anyio.to_thread
import fakeredis
import httpx
import pytest
import test_auth as support
from fastapi import Depends
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.abuse import get_counter_session_factory
from app.auth.gotrue import get_gotrue
from app.config import get_settings
from app.db import get_session
from app.main import create_app, size_worker_threads
from app.models import RateLimitBucket, User
from app.redis_client import get_redis

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
USERS = 100


@pytest.fixture()
def app(auth_env: None, postgres_session: Session, fake: support.FakeGoTrue, redis_fake: fakeredis.FakeRedis) -> Generator[Any, None, None]:
    """The real app on its own small pool: 2 connections for 100 requests, and a short wait so a stall fails fast."""
    engine = create_engine(postgres_session.get_bind().engine.url, pool_size=2, max_overflow=0, pool_timeout=8)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def session() -> Generator[Session, None, None]:
        with factory() as opened:
            yield opened

    application = create_app()
    application.dependency_overrides[get_session] = session
    application.dependency_overrides[get_counter_session_factory] = lambda: factory
    application.dependency_overrides[get_gotrue] = lambda: fake
    application.dependency_overrides[get_redis] = lambda: redis_fake

    @application.get("/_test/read")
    def read(db: Session = Depends(get_session)) -> dict[str, int]:
        return {"one": int(db.scalar(text("SELECT 1")) or 0)}  # returns with its connection still open, as most reads do

    yield application
    engine.dispose()


def _burst(app: Any, requests: list[tuple[str, str, Any]]) -> list[httpx.Response]:
    async def run() -> list[httpx.Response]:
        size_worker_threads()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://localhost", headers={"Origin": support.ORIGIN, "X-Forwarded-For": "203.0.113.9"}, timeout=60) as client:
            return list(await asyncio.gather(*(client.request(m, url, json=body) for m, url, body in requests)))

    return asyncio.run(run())


@pytest.mark.integration
def test_a_hundred_first_sign_ins_at_once_all_succeed(app: Any, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    emails = [f"burst{n}@example.com" for n in range(USERS)]
    ids = {email: str(fake.add_user(email)) for email in emails}
    answers = _burst(app, [("POST", "/api/v1/auth/login", {"email": e, "password": support.PASSWORD}) for e in emails])
    assert [a.status_code for a in answers] == [200] * USERS
    for email, answer in zip(emails, answers, strict=True):
        user = answer.json()["user"]
        assert (user["email"], user["id"]) == (email, ids[email])
    assert postgres_session.scalar(select(func.count()).select_from(User)) == USERS


@pytest.mark.integration
def test_the_guards_still_count_every_wrong_password_in_a_burst(app: Any, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    fake.add_user("target@example.com")
    limit = get_settings().login_failures_per_email_per_15m
    wrong = {"email": "target@example.com", "password": "not the password 1"}
    answers = _burst(app, [("POST", "/api/v1/auth/login", wrong)] * limit)
    assert {a.status_code for a in answers} <= {401, 429}
    counted = postgres_session.scalar(select(RateLimitBucket.count).where(RateLimitBucket.rule == "auth_login_fail:email:15m"))
    assert counted == sum(a.status_code == 401 for a in answers)
    right = _burst(app, [("POST", "/api/v1/auth/login", {"email": "target@example.com", "password": support.PASSWORD})])
    assert right[0].status_code == 429


@pytest.mark.integration
def test_any_read_that_keeps_its_connection_until_the_reply_survives_a_burst(app: Any) -> None:
    answers = _burst(app, [("GET", "/_test/read", None)] * USERS)
    assert [a.status_code for a in answers] == [200] * USERS


def test_there_are_more_threads_than_requests_the_server_accepts() -> None:
    """The Dockerfile's --limit-concurrency is the most requests in the app at once."""
    from pathlib import Path

    docker = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
    accepted = int(docker.split("--limit-concurrency ")[1].split('"')[0].split()[0])

    async def threads() -> float:
        size_worker_threads()
        return anyio.to_thread.current_default_thread_limiter().total_tokens

    assert asyncio.run(threads()) == get_settings().worker_threads > accepted
