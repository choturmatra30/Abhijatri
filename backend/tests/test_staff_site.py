"""The staff dashboard at its secret address, the gate in front of the staff API, and the same-host Origin check."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.auth import csrf
from app.config import Settings
from app.errors import install_error_handlers
from app.staff_site import GATE_COOKIE, gate_is_open, gate_value, is_staff_api, mount_staff_site

SECRET = "t3st-Secret_path-0123456789abcdefXYZ"
HTTPS = "https://api.example.test"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>staff</title>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    return tmp_path


def test_staff_site_is_served_only_at_the_secret_address(site: Path) -> None:
    app = FastAPI()
    assert mount_staff_site(app, site, secret=SECRET) is True
    client = TestClient(app, base_url=HTTPS)
    page = client.get(f"/{SECRET}/")
    assert page.status_code == 200 and "staff" in page.text
    assert page.headers["content-security-policy"].startswith("default-src 'none'; script-src 'self'")
    assert "noindex" in page.headers["x-robots-tag"]
    assert client.get(f"/{SECRET}/assets/app.js").status_code == 200
    assert client.get(f"/{SECRET}/nothing").status_code == 404
    assert client.get("/staff/").status_code == 404, "the old public address is gone"
    assert SECRET not in str(app.openapi()), "the secret never appears in the OpenAPI document"


def test_the_page_and_enter_set_a_strict_gate_cookie(site: Path) -> None:
    app = FastAPI()
    mount_staff_site(app, site, secret=SECRET)
    client = TestClient(app, base_url=HTTPS)
    cookie = client.get(f"/{SECRET}/").headers["set-cookie"]
    assert cookie.startswith(f"{GATE_COOKIE}={gate_value(SECRET)};")
    for flag in ("HttpOnly", "Secure", "Path=/", "SameSite=strict"):
        assert flag.lower() in cookie.lower()
    enter = client.get(f"/{SECRET}/enter", follow_redirects=False)
    assert enter.status_code == 303 and enter.headers["location"] == "./"
    assert GATE_COOKIE in enter.headers["set-cookie"]


def test_nothing_is_mounted_without_a_secret(site: Path) -> None:
    app = FastAPI()
    assert mount_staff_site(app, site, secret="") is False
    assert TestClient(app).get("/staff/").status_code == 404


def test_nothing_is_mounted_without_a_bundle(tmp_path: Path) -> None:
    app = FastAPI()
    assert mount_staff_site(app, tmp_path, secret=SECRET) is False
    assert TestClient(app).get(f"/{SECRET}/").status_code == 404


def test_short_or_unsafe_secrets_are_refused() -> None:
    for bad in ("short", "has/slash-0123456789abcdef0123456789", "space here 0123456789abcdef012345"):
        with pytest.raises(ValueError):
            Settings(_env_file=None, app_env="test", staff_path=bad)  # type: ignore[call-arg]


def test_staff_api_paths() -> None:
    assert is_staff_api("/api/v1/admin") and is_staff_api("/api/v1/admin/reports")
    assert is_staff_api("/api/v1/staff/moderation/reviews")
    assert not is_staff_api("/api/v1/administrators") and not is_staff_api("/api/v1/reviews")


def _gate_app(settings: Settings | SimpleNamespace) -> FastAPI:
    app = FastAPI()

    @app.get("/api/v1/admin/ping")
    def ping(request: Request) -> dict[str, bool]:
        return {"open": gate_is_open(request, settings)}  # type: ignore[arg-type]

    return app


def test_gate_needs_the_cookie_once_a_secret_is_set() -> None:
    settings = Settings(_env_file=None, app_env="test", staff_path=SECRET)  # type: ignore[call-arg]
    client = TestClient(_gate_app(settings), base_url=HTTPS)
    assert client.get("/api/v1/admin/ping").json() == {"open": False}
    client.cookies.set(GATE_COOKIE, "forged")
    assert client.get("/api/v1/admin/ping").json() == {"open": False}
    client.cookies.set(GATE_COOKIE, gate_value(SECRET))
    assert client.get("/api/v1/admin/ping").json() == {"open": True}


def test_without_a_secret_the_gate_is_open_in_development_only() -> None:
    development = Settings(_env_file=None, app_env="test")  # type: ignore[call-arg]
    assert TestClient(_gate_app(development)).get("/api/v1/admin/ping").json() == {"open": True}
    production = SimpleNamespace(staff_path=None, is_production=True)  # fails closed: no secret, no staff API
    assert TestClient(_gate_app(production)).get("/api/v1/admin/ping").json() == {"open": False}  # type: ignore[arg-type]


def _origin_app() -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)

    @app.post("/write")
    def write(request: Request) -> dict[str, str]:
        csrf.check_origin(request)
        return {"ok": "yes"}

    return app


def test_origin_of_the_api_own_host_is_accepted_and_foreign_is_refused() -> None:
    client = TestClient(_origin_app(), base_url="https://api.example.test")
    assert client.post("/write", headers={"Origin": "https://api.example.test"}).status_code == 200
    assert client.post("/write", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/write").status_code == 200  # no Origin header: the token check is the main layer


def test_the_app_hides_the_staff_api_behind_the_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("STAFF_PATH", SECRET)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(), base_url=HTTPS)
        for path in ("/api/v1/admin/staff", "/api/v1/admin/reason-codes", "/api/v1/staff/moderation/reviews"):
            response = client.get(path)
            assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND", path
        assert client.get("/api/v1/health").status_code == 200, "the public API is untouched"
        client.cookies.set(GATE_COOKIE, gate_value(SECRET))
        assert client.get("/api/v1/admin/staff").status_code != 404, "past the gate, the route's own auth answers"
    finally:
        get_settings.cache_clear()
