"""The optional WhatsApp, Telegram or Messenger group of a tour (Verified Users Interface 14.4, TM-D7, #316).

The app's own discussion stays the official channel. Organisers of a confirmed tour may add one link; only active
members of the tour receive it, and it goes away when the tour is cancelled or suspended. The address never enters
the audit log, the change history or a chat line.
"""

import re
import uuid
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.admin import audit
from app.errors import ApiError
from app.tours import policy
from app.tours.models import Tour, TourMember
from app.tours.policy import Viewer, now

APPS = {
    "chat.whatsapp.com": "WHATSAPP",
    "t.me": "TELEGRAM",
    "telegram.me": "TELEGRAM",
    "m.me": "MESSENGER",
    "messenger.com": "MESSENGER",
    "www.messenger.com": "MESSENGER",
}
MAX_URL = 300
_PATH = re.compile(r"/[A-Za-z0-9_+~./-]*[A-Za-z0-9_-][A-Za-z0-9_+~./-]*")


def _refused(code: str) -> ApiError:
    return ApiError("VALIDATION_FAILED", field_errors=[{"field": "url", "code": code}])


def clean(raw: str) -> str:
    """The link as stored: https, one of the allowed hosts, a group path, and nothing else (tracking is dropped)."""
    value = raw.strip()
    try:
        parts = urlsplit(value)
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError as error:
        raise _refused("INVALID_FORMAT") from error
    if parts.scheme.lower() != "https" or parts.username is not None or parts.password is not None or port not in (None, 443):
        raise _refused("INVALID_FORMAT")
    if host not in APPS:
        raise _refused("HOST_NOT_ALLOWED")
    if any(c.isspace() or ord(c) < 33 for c in value) or not _PATH.fullmatch(parts.path) or ".." in parts.path or "//" in parts.path:
        raise _refused("INVALID_FORMAT")
    link = f"https://{host}{parts.path}"
    if len(link) > MAX_URL:
        raise _refused("TOO_LONG")
    return link


def app_of(url: str | None) -> str | None:
    return APPS.get(urlsplit(url).hostname or "") if url else None


def view(tour: Tour, member: TourMember) -> dict[str, Any] | None:
    """For active members only, and never while the tour is suspended or after it was cancelled."""
    if tour.external_group_url is None or member.state != "ACTIVE" or tour.suspended_at is not None or tour.lifecycle == "CANCELLED":
        return None
    return {
        "url": tour.external_group_url,
        "app": app_of(tour.external_group_url),
        "set_at": tour.external_group_set_at.isoformat() if tour.external_group_set_at else None,
    }


def clear(tour: Tour) -> None:
    tour.external_group_url = tour.external_group_set_by = tour.external_group_set_at = None


def take_down(session: Session, tour: Tour) -> None:
    from app.tours import service

    clear(tour)
    tour.version += 1
    service.system_message(session, tour, "GROUP_LINK_REMOVED")


def _managed(session: Session, viewer: Viewer, tour_id: uuid.UUID) -> tuple[Tour, TourMember]:
    tour = policy.locked_tour(session, tour_id)
    member = policy.require(policy.membership(session, tour.id, viewer.user_id), "tour.external_group")
    policy.require_unrestricted(viewer)
    return tour, member


def set_link(session: Session, viewer: Viewer, tour_id: uuid.UUID, raw: str) -> dict[str, Any]:
    from app.tours import service

    tour, member = _managed(session, viewer, tour_id)
    if tour.suspended_at is not None:
        raise ApiError("TOUR_SUSPENDED")
    if not policy.modules_open(tour) or tour.lifecycle not in policy.LIVE_LIFECYCLES:
        raise ApiError("TRANSITION_NOT_ALLOWED")
    link = clean(raw)
    if link != tour.external_group_url:
        tour.external_group_url, tour.external_group_set_by, tour.external_group_set_at = link, viewer.user_id, now()
        tour.version += 1
        service.system_message(session, tour, f"GROUP_LINK_{app_of(link)}")
        audit.record(session, actor=None, action="tour.group_link_set", target_type="tour", target_id=tour.id, metadata={"by": str(viewer.user_id), "app": app_of(link)})
    return {"external_group": view(tour, member), "version": tour.version}


def remove(session: Session, viewer: Viewer, tour_id: uuid.UUID) -> dict[str, Any]:
    """Removing works in every state, and twice."""
    tour, _ = _managed(session, viewer, tour_id)
    if tour.external_group_url is not None:
        take_down(session, tour)
        audit.record(session, actor=None, action="tour.group_link_removed", target_type="tour", target_id=tour.id, metadata={"by": str(viewer.user_id)})
    return {"external_group": None, "version": tour.version}
