"""The staff dashboard, served by this API at a secret address, and the gate in front of the staff API.

The address is ``/<STAFF_PATH>/``. ``STAFF_PATH`` lives only in the deployment's environment and in the dev team's
untracked ``private.local``: no committed file names it, so nobody learns it from the code, the bundle or the
OpenAPI document. There is no ``/staff`` any more.

Opening the address (or ``/<STAFF_PATH>/enter``) sets a gate cookie, an HMAC of the secret. Every staff API request
(``/api/v1/admin/*``, ``/api/v1/staff/*``) must carry it, or it gets the same ``404`` as an unknown address. So a
browser that was never given the link cannot even reach the staff login checks. The gate is an extra layer: the
role, MFA and re-authentication checks on each route stay the real protection.

``make staff-bundle`` builds ``staff/`` with relative asset paths and copies it to ``app/staff_site/``. When the
folder or ``STAFF_PATH`` is missing (local development, tests) nothing is mounted. Changing ``STAFF_PATH`` moves the
page and signs every browser out of the gate.
"""

import hashlib
import hmac
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import RedirectResponse
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.config import Settings, get_settings

SITE_DIR = Path(__file__).parent / "staff_site"
GATE_COOKIE = "__Host-abj_staff_gate"
GATE_MAX_AGE_SECONDS = 12 * 60 * 60
STAFF_API_PREFIXES = ("/api/v1/admin", "/api/v1/staff")
ROUTE_NAMES = frozenset({"staff", "staff-enter"})  # route labels for the ops counters, never the path itself
STAFF_HEADERS = {
    "X-Robots-Tag": "noindex, nofollow, noarchive",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), payment=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: https://*.supabase.co; "
        "media-src https://*.supabase.co; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
}


def gate_value(secret: str) -> str:
    return hmac.new(secret.encode(), b"abhijatri-staff-gate-v1", hashlib.sha256).hexdigest()


def is_staff_api(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in STAFF_API_PREFIXES)


def gate_is_open(request: Request, settings: Settings) -> bool:
    """Without STAFF_PATH the gate is open outside production (development, tests) and shut in production."""
    if not settings.staff_path:
        return not settings.is_production
    cookie = request.cookies.get(GATE_COOKIE)
    return cookie is not None and hmac.compare_digest(cookie, gate_value(settings.staff_path))


def _set_gate(response: Response, secret: str) -> None:
    response.set_cookie(
        GATE_COOKIE,
        gate_value(secret),
        max_age=GATE_MAX_AGE_SECONDS,
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )


class StaffFiles(StaticFiles):
    def __init__(self, *, secret: str, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.secret = secret

    def file_response(self, full_path: str | Path, stat_result: object, scope: Scope, status_code: int = 200):  # type: ignore[no-untyped-def,override]
        response = super().file_response(full_path, stat_result, scope, status_code)  # type: ignore[arg-type]
        response.headers.update(STAFF_HEADERS)
        if str(full_path).endswith("index.html"):
            _set_gate(response, self.secret)
        return response


def mount_staff_site(application: FastAPI, directory: Path = SITE_DIR, secret: str | None = None) -> bool:
    secret = secret if secret is not None else get_settings().staff_path
    if not secret or not (directory / "index.html").is_file():
        return False
    base = f"/{secret}"

    # Sets the gate for a page served elsewhere (`make staff-live`: local page, production API) and goes to the page.
    @application.get(f"{base}/enter", include_in_schema=False, name="staff-enter")
    def enter() -> RedirectResponse:
        response = RedirectResponse("./", status_code=303)
        response.headers.update(STAFF_HEADERS)
        _set_gate(response, secret)
        return response

    application.mount(base, StaffFiles(directory=directory, html=True, secret=secret), name="staff")
    return True
