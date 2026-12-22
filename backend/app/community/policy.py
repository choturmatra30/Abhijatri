"""Who may see and do what in the Community (Community-Backend 3.3, 5.1, 6.2). The only place that decides 404 or 403.

Gate order on every member route: feature flag -> signed in -> community exists and is readable (else 404) ->
action permission (403 with a specific code) -> resource state (409). Any failure before "readable" is a 404, so
a private community is never revealed. A staff role changes nothing on member routes: staff act only through
``/admin``, where ``via_staff`` is set.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.admin import audit
from app.auth.sessions import Principal
from app.community.models import Community, CommunityMembership
from app.errors import ApiError
from app.models import Sanction
from app.tours.policy import feature_on, now

PRESENT = ("ACTIVE", "MUTED")  # statuses that count as being in the community
MODERATING_ROLES = ("OWNER", "MODERATOR")
MEMBER_ACTIONS = ("community.read", "community.post", "community.join", "community.leave", "community.moderate", "community.manage")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{2,59}")
Lock = Literal["share", "update"]


def enabled() -> bool:
    return feature_on("community")


def require_enabled() -> None:
    """Router dependency: with the flag off every community route is a 404, signed in or not."""
    if not enabled():
        raise ApiError("NOT_FOUND")


def invalid(field: str, code: str = "INVALID_VALUE") -> ApiError:
    return ApiError("VALIDATION_FAILED", field_errors=[{"field": field, "code": code}])


@dataclass(frozen=True)
class Actor:
    principal: Principal
    user_id: uuid.UUID
    display_name: str
    verified: bool
    restricted: bool  # a posting restriction or suspension in force
    staff_role: str | None


@dataclass(frozen=True)
class Access:
    community: Community
    row: CommunityMembership | None  # the actor's row in any status
    via_staff: bool = False  # True only on /admin routes

    @property
    def membership(self) -> CommunityMembership | None:
        """The actor's row while they are in the community (active or muted), else None."""
        return self.row if self.row is not None and self.row.status in PRESENT else None

    @property
    def is_private(self) -> bool:
        return self.community.kind == "PRIVATE"


def actor_for(session: Session, principal: Principal) -> Actor:
    from app.admin.cases import is_verified_member

    moment = now()
    restricted = session.scalar(
        select(Sanction.id).where(
            Sanction.user_id == principal.user.id,
            Sanction.state == "active",
            Sanction.kind.in_(("posting_restriction", "suspension")),
            or_(Sanction.ends_at.is_(None), Sanction.ends_at > moment),
        )
    )
    return Actor(
        principal=principal,
        user_id=principal.user.id,
        display_name=principal.user.display_name,
        verified=is_verified_member(session, principal.user.id),
        restricted=restricted is not None,
        staff_role=principal.role,
    )


def effective_status(membership: CommunityMembership, at: datetime | None = None) -> str:
    """A mute that has run out no longer counts, even before the job clears it."""
    if membership.status == "MUTED" and membership.muted_until is not None and membership.muted_until <= (at or now()):
        return "ACTIVE"
    return membership.status


def _active(access: Access) -> bool:
    return access.membership is not None and effective_status(access.membership) == "ACTIVE"


def can(actor: Actor, action: str, access: Access) -> bool:
    community, membership = access.community, access.membership
    if action == "community.read":
        return not access.is_private or membership is not None
    if action == "community.post":
        return actor.verified and not actor.restricted and _active(access) and community.status == "ACTIVE"
    if action == "community.join":
        return actor.verified and not access.is_private and community.status == "ACTIVE" and (access.row is None or access.row.status == "LEFT")
    if action == "community.leave":
        return membership is not None and membership.role != "OWNER"
    if action == "community.moderate":
        if access.via_staff and actor.staff_role in ("moderator", "superadmin"):
            return True
        return membership is not None and membership.role in MODERATING_ROLES and _active(access)
    if action == "community.manage":
        if access.via_staff and actor.staff_role == "superadmin":
            return True
        return access.is_private and membership is not None and membership.role == "OWNER" and _active(access)
    raise ValueError(f"unknown community action {action!r}")


def permissions(actor: Actor, access: Access) -> list[str]:
    return [action for action in MEMBER_ACTIONS if can(actor, action, access)]


# ---- loading ----


def lock_community(session: Session, community_id: uuid.UUID, lock: Lock) -> Community | None:
    """``share`` for writes that only need the community not to change under them (posts, replies, reports);
    ``update`` for anything that changes it or its membership count. Always the first lock taken (7.1)."""
    return session.scalar(
        select(Community).where(Community.id == community_id).with_for_update(read=lock == "share").execution_options(populate_existing=True)
    )


def membership_row(session: Session, community_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False) -> CommunityMembership | None:
    query = select(CommunityMembership).where(CommunityMembership.community_id == community_id, CommunityMembership.user_id == user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return session.scalar(query)


def lock_memberships(session: Session, community_id: uuid.UUID, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, CommunityMembership]:
    """Several rows of one community, always in ``user_id`` order so two requests cannot deadlock."""
    rows = session.scalars(
        select(CommunityMembership)
        .where(CommunityMembership.community_id == community_id, CommunityMembership.user_id.in_(set(user_ids)))
        .order_by(CommunityMembership.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {row.user_id: row for row in rows}


def community_id_for(session: Session, slug: str | None) -> uuid.UUID | None:
    """None for an unknown address, and for text that could never be one."""
    if slug is None or SLUG.fullmatch(slug) is None:
        return None
    return session.scalar(select(Community.id).where(Community.slug == slug))


def load_readable(
    session: Session,
    actor: Actor,
    *,
    slug: str | None = None,
    community_id: uuid.UUID | None = None,
    lock: Lock | None = None,
    lock_member: bool = False,
) -> Access:
    """The community and the actor's place in it, or 404. With ``lock_member`` the row is locked and an
    expired mute is cleared, so a role or mute read here is the current one."""
    if community_id is None:
        community_id = community_id_for(session, slug)
    community = None
    if community_id is not None:
        community = lock_community(session, community_id, lock) if lock else session.get(Community, community_id)
    if community is None:
        raise ApiError("NOT_FOUND")
    row = membership_row(session, community.id, actor.user_id, lock=lock_member)
    if lock_member and row is not None:
        clear_expired_mute(session, row)
    access = Access(community, row)
    if not can(actor, "community.read", access):
        raise ApiError("NOT_FOUND")
    return access


def clear_expired_mute(session: Session, row: CommunityMembership, at: datetime | None = None) -> bool:
    """End a mute whose time has passed, on a locked row. An audit event, no moderation action (D-16)."""
    if row.status != "MUTED" or effective_status(row, at) != "ACTIVE":
        return False
    row.status, row.muted_until = "ACTIVE", None
    row.version += 1
    session.flush()
    audit.record(session, actor=None, action="community.mute_expired", target_type="community", target_id=row.community_id, metadata={"member": str(row.user_id)})
    return True


# ---- permission checks with their specific codes ----


def require_verified(actor: Actor) -> None:
    if not actor.verified:
        raise ApiError("VERIFICATION_REQUIRED")


def require_open_for_writes(community: Community) -> None:
    if community.status != "ACTIVE":
        raise ApiError("INVALID_TRANSITION")  # archived: read only


def require_post(actor: Actor, access: Access) -> CommunityMembership:
    require_verified(actor)
    if actor.restricted:
        raise ApiError("ACCOUNT_RESTRICTED")
    membership = access.membership
    if membership is None:
        raise ApiError("COMMUNITY_MEMBERSHIP_REQUIRED")
    if effective_status(membership) != "ACTIVE":
        raise ApiError("COMMUNITY_MUTED")
    require_open_for_writes(access.community)
    return membership


def require_moderate(actor: Actor, access: Access) -> None:
    if not can(actor, "community.moderate", access):
        raise ApiError("FORBIDDEN")


def require_manage(actor: Actor, access: Access) -> None:
    if not can(actor, "community.manage", access):
        raise ApiError("FORBIDDEN")


def check_version(current: int, expected: int) -> None:
    if current != expected:
        raise ApiError("EDIT_CONFLICT", details={"current": current})
