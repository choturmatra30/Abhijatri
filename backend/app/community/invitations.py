"""Invitations to private communities (Community-Backend 5.3.20 to 5.3.22, 5.4.3 to 5.4.5).

An inviter names someone they can already see in the Community (CD-2). Whatever the reason a person can't be
invited (unknown, never seen, not verified, blocked), the answer is the same, so the route reveals nothing.
"""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, or_, select, tuple_
from sqlalchemy.orm import Session, aliased

from app.admin import audit
from app.admin.cases import is_verified_member
from app.community import membership, policy
from app.community import schemas as S
from app.community.blocks import blocked_between
from app.community.limits import Meter
from app.community.models import (
    Community,
    CommunityInvitation,
    CommunityMembership,
    CommunityPost,
    CommunityReply,
)
from app.community.policy import Access, Actor
from app.config import get_settings
from app.errors import ApiError
from app.notify import events
from app.tours.policy import now


def visible_to(session: Session, inviter_id: uuid.UUID, other_id: uuid.UUID) -> bool:
    """Has the inviter been shown this person? As the author of something published in a community the inviter can
    read, in the member list of a shared private community, or as a member of a community the inviter moderates."""
    mine, theirs = aliased(CommunityMembership), aliased(CommunityMembership)
    in_member_list = (
        select(mine.user_id)
        .join(theirs, theirs.community_id == mine.community_id)
        .join(Community, Community.id == mine.community_id)
        .where(
            mine.user_id == inviter_id, mine.status.in_(policy.PRESENT), theirs.user_id == other_id, theirs.status.in_(policy.PRESENT),
            or_(Community.kind == "PRIVATE", mine.role.in_(policy.MODERATING_ROLES)),
        )
    )
    joined = select(CommunityMembership.community_id).where(CommunityMembership.user_id == inviter_id, CommunityMembership.status.in_(policy.PRESENT))
    readable = or_(Community.kind != "PRIVATE", Community.id.in_(joined))
    wrote_post = (
        select(CommunityPost.id)
        .join(Community, Community.id == CommunityPost.community_id)
        .where(CommunityPost.author_user_id == other_id, CommunityPost.status == "PUBLISHED", readable)
    )
    wrote_reply = (
        select(CommunityReply.id)
        .join(CommunityPost, CommunityPost.id == CommunityReply.post_id)
        .join(Community, Community.id == CommunityPost.community_id)
        .where(CommunityReply.author_user_id == other_id, CommunityReply.status == "PUBLISHED", CommunityPost.status == "PUBLISHED", readable)
    )
    return bool(session.scalar(select(or_(in_member_list.exists(), wrote_post.exists(), wrote_reply.exists()))))


def send(session: Session, actor: Actor, meter: Meter, slug: str, invitee_id: uuid.UUID) -> tuple[dict[str, Any], int]:
    access = policy.load_readable(session, actor, slug=slug, lock="update", lock_member=True)
    policy.require_moderate(actor, access)
    community = access.community
    if not access.is_private:
        raise ApiError("INVALID_TRANSITION")  # open communities are joined, not invited to
    policy.require_open_for_writes(community)
    current = policy.membership_row(session, community.id, invitee_id)
    if current is not None and current.status in policy.PRESENT:
        raise ApiError("ALREADY_MEMBER")
    if blocked_between(session, actor.user_id, invitee_id) or not is_verified_member(session, invitee_id) or not visible_to(session, actor.user_id, invitee_id):
        raise ApiError("INVITATION_NOT_ALLOWED")
    pending = session.scalar(
        select(CommunityInvitation)
        .where(CommunityInvitation.community_id == community.id, CommunityInvitation.invitee_user_id == invitee_id, CommunityInvitation.status == "PENDING")
        .with_for_update()
    )
    if pending is not None:
        if S.invitation_status(pending) == "PENDING":
            return S.invitations(session, [pending], with_invitee=True)[0], 200
        expire(session, pending)
    membership.ensure_room(session, community)
    meter.invitation(community.id)
    moment = now()
    invitation = CommunityInvitation(
        community_id=community.id, invitee_user_id=invitee_id, invited_by=actor.user_id, status="PENDING",
        created_at=moment, expires_at=moment + timedelta(days=get_settings().community_invitation_days),
    )
    session.add(invitation)
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.invitation_sent", target_type="community", target_id=community.id,
        metadata={"invitation_id": str(invitation.id), "invitee": str(invitee_id)},
    )
    events.emit(session, "community.invitation_received", invitation.id, {"user_id": str(invitee_id)}, aggregate_type="community_invitation")
    return S.invitations(session, [invitation], with_invitee=True)[0], 201


def expire(session: Session, invitation: CommunityInvitation) -> None:
    invitation.status, invitation.decided_at = "EXPIRED", invitation.expires_at
    session.flush()
    _audit(session, None, "community.invitation_expired", invitation)


def _audit(session: Session, actor: Actor | None, action: str, invitation: CommunityInvitation) -> None:
    audit.record(
        session, actor=actor.principal if actor else None, action=action, target_type="community", target_id=invitation.community_id,
        metadata={"invitation_id": str(invitation.id)},
    )


def _locked(session: Session, invitation_id: uuid.UUID) -> CommunityInvitation:
    """The invitation, locked and still open. It may have been answered, revoked or run out meanwhile."""
    row = session.scalar(
        select(CommunityInvitation).where(CommunityInvitation.id == invitation_id).with_for_update().execution_options(populate_existing=True)
    )
    if row is None:
        raise ApiError("NOT_FOUND")
    if S.invitation_status(row) != "PENDING":
        raise ApiError("INVITATION_NOT_PENDING")
    return row


def _community_of(session: Session, actor: Actor, invitation_id: uuid.UUID) -> uuid.UUID:
    """Only the invitee may learn that the invitation exists."""
    community_id = session.scalar(
        select(CommunityInvitation.community_id).where(CommunityInvitation.id == invitation_id, CommunityInvitation.invitee_user_id == actor.user_id)
    )
    if community_id is None:
        raise ApiError("NOT_FOUND")
    return community_id


def accept(session: Session, actor: Actor, invitation_id: uuid.UUID) -> dict[str, Any]:
    community = policy.lock_community(session, _community_of(session, actor, invitation_id), "update")
    if community is None:
        raise ApiError("NOT_FOUND")
    policy.require_verified(actor)
    invitation = _locked(session, invitation_id)
    policy.require_open_for_writes(community)
    if blocked_between(session, actor.user_id, invitation.invited_by):
        raise ApiError("INVITATION_NOT_ALLOWED")  # one of them blocked the other after it was sent
    current = policy.membership_row(session, community.id, actor.user_id)
    if current is None or current.status not in policy.PRESENT:
        membership.ensure_room(session, community)
    row = membership.admit(session, community, actor.user_id, allow_removed=True)  # the invitation is the approval
    invitation.status, invitation.decided_at = "ACCEPTED", now()
    session.flush()
    membership.close_other_ways_in(session, community.id, actor.user_id, invitation="ACCEPTED", request="WITHDRAWN")
    _audit(session, actor, "community.invitation_accepted", invitation)
    return S.community_detail(session, actor, Access(community, row))


def decline(session: Session, actor: Actor, invitation_id: uuid.UUID) -> dict[str, Any]:
    _community_of(session, actor, invitation_id)
    invitation = _locked(session, invitation_id)
    invitation.status, invitation.decided_at = "DECLINED", now()
    session.flush()
    _audit(session, actor, "community.invitation_declined", invitation)
    return S.invitations(session, [invitation], with_invitee=False)[0]


def revoke(session: Session, actor: Actor, invitation_id: uuid.UUID) -> dict[str, Any]:
    community_id = session.scalar(select(CommunityInvitation.community_id).where(CommunityInvitation.id == invitation_id))
    if community_id is None:
        raise ApiError("NOT_FOUND")
    access = policy.load_readable(session, actor, community_id=community_id, lock="share", lock_member=True)
    policy.require_moderate(actor, access)
    invitation = _locked(session, invitation_id)
    invitation.status, invitation.decided_at = "REVOKED", now()
    session.flush()
    _audit(session, actor, "community.invitation_revoked", invitation)
    return S.invitations(session, [invitation], with_invitee=True)[0]


_Query = Select[CommunityInvitation]


def _by_status(query: _Query, status: str) -> _Query:
    """Filters see an invitation as expired from its date on, like the answers do."""
    moment = now()
    if status == "PENDING":
        return query.where(CommunityInvitation.status == "PENDING", CommunityInvitation.expires_at > moment)
    if status == "EXPIRED":
        return query.where(or_(CommunityInvitation.status == "EXPIRED", (CommunityInvitation.status == "PENDING") & (CommunityInvitation.expires_at <= moment)))
    return query.where(CommunityInvitation.status == status)


def _page(session: Session, query: _Query, tag: str, after: str | None, limit: int, *, with_invitee: bool) -> dict[str, Any]:
    position = S.time_cursor(after, tag)
    if position is not None:
        query = query.where(tuple_(CommunityInvitation.created_at, CommunityInvitation.id) < position)
    found = session.scalars(query.order_by(CommunityInvitation.created_at.desc(), CommunityInvitation.id.desc()).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor(tag, page[-1].created_at, page[-1].id) if len(found) > limit else None
    return {"items": S.invitations(session, page, with_invitee=with_invitee), "next_cursor": cursor}


def mine(session: Session, actor: Actor, *, status: str, after: str | None, limit: int) -> dict[str, Any]:
    query = _by_status(select(CommunityInvitation).where(CommunityInvitation.invitee_user_id == actor.user_id), status)
    return _page(session, query, "my-invitations", after, limit, with_invitee=False)


def of_community(session: Session, actor: Actor, slug: str, *, after: str | None, limit: int) -> dict[str, Any]:
    access = policy.load_readable(session, actor, slug=slug)
    policy.require_moderate(actor, access)
    query = _by_status(select(CommunityInvitation).where(CommunityInvitation.community_id == access.community.id), "PENDING")
    return _page(session, query, "community-invitations", after, limit, with_invitee=True)
