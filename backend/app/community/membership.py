"""Joining, leaving and the member list (Community-Backend 5.3.4, 5.3.5, 5.3.26, 7.8).

``admit`` is the only code that puts a person into a community, whichever way they came, so an unfinished mute is
always applied. ``ensure_room`` is checked before it wherever the community has a size limit.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import case, func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.admin import audit
from app.community import policy
from app.community import schemas as S
from app.community.models import (
    Community,
    CommunityInvitation,
    CommunityJoinRequest,
    CommunityMembership,
)
from app.community.policy import Access, Actor
from app.config import get_settings
from app.errors import ApiError
from app.tours.policy import now


def present_count(session: Session, community_id: uuid.UUID) -> int:
    return session.scalar(
        select(func.count()).select_from(CommunityMembership).where(CommunityMembership.community_id == community_id, CommunityMembership.status.in_(policy.PRESENT))
    ) or 0


def ensure_room(session: Session, community: Community) -> None:
    """Private communities hold 200 people. The caller holds the community row FOR UPDATE, so two approvals at
    199 cannot both pass."""
    if community.kind == "PRIVATE" and present_count(session, community.id) >= get_settings().community_private_members_max:
        raise ApiError("COMMUNITY_FULL")


def admit(session: Session, community: Community, user_id: uuid.UUID, *, allow_removed: bool) -> CommunityMembership:
    """Make a person a member. A mute that had not ended when they left is still on when they return."""
    moment = now()
    created = session.scalar(
        insert(CommunityMembership)
        .values(community_id=community.id, user_id=user_id, role="MEMBER", status="ACTIVE", joined_at=moment, version=1, published_posts=0)
        .on_conflict_do_nothing()
        .returning(CommunityMembership.user_id)
    )
    row = policy.membership_row(session, community.id, user_id, lock=True)
    if row is None:  # the insert either created the row or found it
        raise ApiError("NOT_FOUND")
    if created is not None:
        return row
    if row.status in policy.PRESENT:
        raise ApiError("ALREADY_MEMBER")
    if row.status == "REMOVED" and not allow_removed:
        raise ApiError("FORBIDDEN")  # a removed person cannot let themselves back in (D-05)
    muted = row.muted_until is not None and row.muted_until > moment
    row.status = "MUTED" if muted else "ACTIVE"
    row.muted_until = row.muted_until if muted else None
    row.role, row.role_since, row.joined_at, row.left_at = "MEMBER", None, moment, None
    row.version += 1
    session.flush()
    return row


def close_other_ways_in(session: Session, community_id: uuid.UUID, user_id: uuid.UUID, *, invitation: str, request: str) -> None:
    """Once someone is in, their other open invitation or request has nothing left to decide."""
    moment = now()
    session.execute(
        update(CommunityInvitation)
        .where(CommunityInvitation.community_id == community_id, CommunityInvitation.invitee_user_id == user_id, CommunityInvitation.status == "PENDING")
        .values(status=invitation, decided_at=moment)
    )
    session.execute(
        update(CommunityJoinRequest)
        .where(CommunityJoinRequest.community_id == community_id, CommunityJoinRequest.user_id == user_id, CommunityJoinRequest.status == "PENDING")
        .values(status=request, decided_at=moment)
    )


def join(session: Session, actor: Actor, slug: str) -> dict[str, Any]:
    access = policy.load_readable(session, actor, slug=slug, lock="share")
    if access.is_private:
        raise ApiError("NOT_FOUND")  # a private community is never joined this way, not even by its members
    policy.require_verified(actor)
    policy.require_open_for_writes(access.community)
    row = admit(session, access.community, actor.user_id, allow_removed=False)
    audit.record(session, actor=actor.principal, action="community.joined", target_type="community", target_id=access.community.id)
    return S.community_detail(session, actor, Access(access.community, row))


def leave(session: Session, actor: Actor, slug: str) -> dict[str, Any]:
    access = policy.load_readable(session, actor, slug=slug, lock="share", lock_member=True)
    row = access.membership
    if row is None:
        raise ApiError("COMMUNITY_MEMBERSHIP_REQUIRED")
    if row.role == "OWNER":
        raise ApiError("OWNER_MUST_TRANSFER")
    set_left(session, row)
    audit.record(session, actor=actor.principal, action="community.left", target_type="community", target_id=access.community.id)
    return {"left": True}


def set_left(session: Session, row: CommunityMembership) -> None:
    """``muted_until`` stays on the row, so leaving does not shorten a mute."""
    row.status, row.role, row.role_since, row.left_at = "LEFT", "MEMBER", None, now()
    row.version += 1
    session.flush()


ROLE_RANK = case((CommunityMembership.role == "OWNER", 0), (CommunityMembership.role == "MODERATOR", 1), else_=2)


def listing(session: Session, actor: Actor, slug: str, *, status: str | None, after: str | None, limit: int) -> dict[str, Any]:
    """Private: every member sees it. Open: moderators only, so nobody can harvest who follows a place (D-12)."""
    access = policy.load_readable(session, actor, slug=slug)
    moderator = policy.can(actor, "community.moderate", access)
    if not moderator and (not access.is_private or status is not None):
        raise ApiError("FORBIDDEN")
    moment = now()
    query = select(CommunityMembership, ROLE_RANK).where(CommunityMembership.community_id == access.community.id, CommunityMembership.status.in_(policy.PRESENT))
    if status == "MUTED":
        query = query.where(CommunityMembership.status == "MUTED", CommunityMembership.muted_until > moment)
    elif status == "ACTIVE":
        query = query.where(or_(CommunityMembership.status == "ACTIVE", CommunityMembership.muted_until <= moment))
    if after is not None:
        rank, joined, user = S.decode_cursor(after, "members", 3)
        position: tuple[int, datetime, uuid.UUID] = (S.cursor_number(rank), S.cursor_time(joined), S.cursor_id(user))
        query = query.where(tuple_(ROLE_RANK, CommunityMembership.joined_at, CommunityMembership.user_id) > position)
    found = session.execute(query.order_by(ROLE_RANK, CommunityMembership.joined_at, CommunityMembership.user_id).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor("members", page[-1][1], page[-1][0].joined_at, page[-1][0].user_id) if len(found) > limit else None
    return {"items": S.members(session, [row[0] for row in page], for_moderator=moderator), "next_cursor": cursor}
