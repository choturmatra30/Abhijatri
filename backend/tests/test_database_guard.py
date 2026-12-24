"""#302: the check that stands before every test that drops tables or schemas."""

import pytest
import test_ledgers_api
import test_rls
from conftest import is_test_database, require_test_database


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:p@127.0.0.1:55444/dev_test",
        "postgresql+psycopg://u:p@127.0.0.1/dev_test?sslmode=disable",
        "postgresql+psycopg:///dev_test?host=/home/me/pg/socket",  # a socket path has slashes after the name
        "postgresql+psycopg://u@/dev_test?host=/run/postgresql&port=5433",
        "postgresql:///dev_test",  # host and port come from PGHOST and PGPORT
    ],
)
def test_accepted(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGHOST", "/run/postgresql")
    monkeypatch.setenv("PGPORT", "5433")
    monkeypatch.setenv("TEST_DATABASE_URL", url)
    assert is_test_database(url) and require_test_database() == url


REFUSED = [
    "postgresql+psycopg://u:p@127.0.0.1/production",
    "postgresql+psycopg://u:p@127.0.0.1/production?host=/run/my_test",  # the old check read the end of the socket path
    "postgresql+psycopg://u:p@127.0.0.1/dev_test?dbname=production",  # libpq takes the name from the query
    "postgresql+psycopg://u:p@127.0.0.1/dev_test?service=production",
    "postgresql+psycopg://u:p@127.0.0.1/",
    "postgresql+psycopg://u:p@127.0.0.1",
]


@pytest.mark.parametrize("url", REFUSED)
def test_refused_before_anything_is_opened(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def never(*args: object, **kwargs: object) -> None:
        raise AssertionError("the database was opened")

    monkeypatch.setenv("TEST_DATABASE_URL", url)
    for module in (test_ledgers_api, test_rls):
        monkeypatch.setattr(module, "create_engine", never)
        monkeypatch.setattr(module, "_alembic", never)
    for opens in (require_test_database, lambda: next(test_ledgers_api.legacy_database.__wrapped__()), test_rls.test_every_public_table_has_row_level_security):
        with pytest.raises(pytest.fail.Exception, match="Refusing to reset"):
            opens()
