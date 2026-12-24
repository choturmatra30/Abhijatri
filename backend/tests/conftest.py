import os
from collections.abc import Generator
from datetime import datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings

# Tests must not read the developer's local .env (it enables the staff test header and sets the ops token).
# This runs before any other app import, because importing app.db already caches the settings.
Settings.model_config["env_file"] = None
os.environ.setdefault("APP_ENV", "development")
# Tests never call the live breach service; tests/test_breach.py exercises it with a fake transport.
os.environ.setdefault("PASSWORD_BREACH_CHECK_ENABLED", "false")
# The app's own engine (rate-limit buckets, counters) must hit the test database, never the dev one.
if os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
get_settings.cache_clear()

from app import models  # noqa: E402, F401
from app.admin import audit as _audit  # noqa: E402
from app.db import Base  # noqa: E402

# An audit action that is not listed in app.audit_actions fails the test that wrote it (Moderation spec 6.6).
_audit.STRICT = True


def pytest_configure(config: pytest.Config) -> None:
    """Stack every local run into Docs/Testing (test register and run log); skipped on CI and when
    ABHIJATRI_TEST_RECORD=0. The recorder lives in tools/test-records/, outside the deployed backend."""
    import importlib.util
    from pathlib import Path

    folder = Path(__file__).resolve().parents[2] / "tools" / "test-records"
    if not (folder / "testrecords.py").is_file():
        return
    modules = []
    for name in ("testrecords", "pytest_recorder"):
        spec = importlib.util.spec_from_file_location(f"abhijatri_{name}", folder / f"{name}.py")
        if spec is None or spec.loader is None:
            return
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    core, recorder = modules
    if core.enabled():
        recorder.register(config, core)


def is_test_database(value: str) -> bool:
    """True when the URL opens a database named ``..._test``. SQLAlchemy reads the name, because a socket path in the
    query (``?host=/run/postgresql``) has slashes too (#302). A ``dbname`` in the query would win over the path, so
    it must pass as well."""
    url = make_url(value)
    named = url.query.get("dbname", ())
    names = [url.database or "", *([named] if isinstance(named, str) else named)]
    return "service" not in url.query and all(name.endswith("_test") for name in names)


def require_test_database() -> str:
    """The one guard before any test drops tables or schemas."""
    value = os.getenv("TEST_DATABASE_URL", "")
    if not value:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    if not is_test_database(value):
        pytest.fail("Refusing to reset a database whose name does not end with '_test'")
    return value


def backdate_decisions(session: Session, when: "datetime", **where: object) -> None:
    """Move decisions into the past for a test. The table is append-only, so the guard is lifted for this one
    statement only (never in application code); the next statement is guarded again."""
    from sqlalchemy import update as _update

    session.execute(text("ALTER TABLE moderation_actions DISABLE TRIGGER moderation_actions_no_change"))
    try:
        session.execute(_update(models.ModerationActionRecord).where(*[getattr(models.ModerationActionRecord, k) == v for k, v in where.items()]).values(created_at=when))
    finally:
        session.execute(text("ALTER TABLE moderation_actions ENABLE TRIGGER moderation_actions_no_change"))


@pytest.fixture(autouse=True)
def _real_phone_codes(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Tests exercise the real SMS code flow; the temporary PHONE_AUTO_VERIFY switch is tested on its own."""
    monkeypatch.setenv("PHONE_AUTO_VERIFY", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def postgres_session() -> Generator[Session, None, None]:
    engine = create_engine(require_test_database(), pool_pre_ping=True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
        session.rollback()
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:  # drop_all leaves functions behind; the migration check needs a clean database
        connection.execute(text("DROP FUNCTION IF EXISTS audit_events_are_append_only()"))
        connection.execute(text("DROP FUNCTION IF EXISTS moderation_actions_are_append_only()"))
        for function in ("ledger_expense_amounts_add_up", "ledger_rows_are_append_only", "ledger_participant_account_gone", "community_moderation_actions_are_append_only"):
            connection.execute(text(f"DROP FUNCTION IF EXISTS {function}() CASCADE"))
    engine.dispose()

