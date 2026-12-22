"""Asking to join a private community with its share token (Community-Backend 5.3.23 to 5.3.25, 5.4.6, 5.4.7).

The token never admits anyone: a moderator decides. An unknown address, an archived community, one without a link
and a wrong token all give the same 404.
"""

import hmac
import uuid
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app import crypto
from app.admin import audit
from app.admin.cases import is_verified_member
from app.community import membership, moderation, policy
from app.community import schemas as S
from app.community.communities import SHARE_LABEL
from app.community.limits import Meter
from app.community.models import Community, CommunityJoinRequest
from app.community.policy import Actor
from app.config import get_settings
from app.errors import ApiError
from app.notify import events
from app.tours.policy import now


def token_matches(community: Community, token: str) -> bool:
    key_id = community.share_token_key_id
    if community.share_token_digest is None or key_id is None or key_id not in get_settings().hmac_keyring:
        return False
    return hmac.compare_digest(crypto.digest(SHARE_LABEL, key_id, token), community.share_token_digest)


def create(session: Session, actor: Actor, meter: Meter, slug: str, body: S.JoinRequestCreate) -> tuple[dict[str, Any], int]:
    policy.require_verified(actor)
    meter.share_guard()
    message = S.optional_text(body.message, "message", 500)
    community_id = policy.community_id_for(session, slug)
    community = policy.lock_community(session, community_id, "update") if community_id is not None else None
    if community is None or community.kind != "PRIVATE" or community.status != "ACTIVE" or not token_matches(community, body.share_token):
        meter.share_failed()
        raise ApiError("NOT_FOUND")
    row = policy.membership_row(session, community.id, actor.user_id)
    if row is not None and row.status in policy.PRESENT:
        raise ApiError("ALREADY_MEMBER")
    pending = session.scalar(
        select(CommunityJoinRequest).where(
            CommunityJoinRequest.community_id == community.id, CommunityJoinRequest.user_id == actor.user_id, CommunityJoinRequest.status == "PENDING"
        )
    )
    if pending is not None:
        return {"id": str(pending.id), "status": pending.status}, 200
    request = CommunityJoinRequest(community_id=community.id, user_id=actor.user_id, message=message, status="PENDING", created_at=now())
    session.add(request)
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.join_requested", target_type="community", target_id=community.id,
        metadata={"join_request_id": str(request.id)},
    )
    return {"id": str(request.id), "status": request.status}, 201


def _locked(session: Session, request_id: uuid.UUID) -> CommunityJoinRequest:
    row = session.scalar(
        select(CommunityJoinRequest).where(CommunityJoinRequest.id == request_id).with_for_update().execution_options(populate_existing=True)
    )
    if row is None:
        raise ApiError("NOT_FOUND")
    if row.status != "PENDING":
        raise ApiError("INVALID_TRANSITION")
    return row


def withdraw(session: Session, actor: Actor, request_id: uuid.UUID) -> dict[str, Any]:
    requester = session.scalar(select(CommunityJoinRequest.user_id).where(CommunityJoinRequest.id == request_id))
    if requester != actor.user_id:
        raise ApiError("NOT_FOUND")
    row = _locked(session, request_id)
    row.status, row.decided_at = "WITHDRAWN", now()
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.join_withdrawn", target_type="community", target_id=row.community_id,
        metadata={"join_request_id": str(row.id)},
    )
    return {"id": str(row.id), "status": row.status}


def mine(session: Session, actor: Actor) -> dict[str, Any]:
    """The community is named only once the request is approved, so a pending request reveals nothing."""
    rows = session.execute(
        select(CommunityJoinRequest, Community)
        .join(Community, Community.id == CommunityJoinRequest.community_id)
        .where(CommunityJoinRequest.user_id == actor.user_id)
        .order_by(CommunityJoinRequest.created_at.desc(), CommunityJoinRequest.id.desc())
        .limit(100)
    ).all()
    return {
        "items": [
            {"id": str(r.id), "status": r.status, "created_at": S.iso(r.created_at), "community": S.community_label(c) if r.status == "APPROVED" else None}
            for r, c in rows
        ]
    }


def of_community(session: Session, actor: Actor, slug: str, *, status: str, after: str | None, limit: int) -> dict[str, Any]:
    access = policy.load_readable(session, actor, slug=slug)
    policy.require_moderate(actor, access)
    query = select(CommunityJoinRequest).where(CommunityJoinRequest.community_id == access.community.id, CommunityJoinRequest.status == status)
    position = S.time_cursor(after, "join-requests")
    if position is not None:
        query = query.where(tuple_(CommunityJoinRequest.created_at, CommunityJoinRequest.id) > position)
    found = session.scalars(query.order_by(CommunityJoinRequest.created_at, CommunityJoinRequest.id).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor("join-requests", page[-1].created_at, page[-1].id) if len(found) > limit else None
    return {"items": S.join_requests(session, page), "next_cursor": cursor}


def decide(session: Session, actor: Actor, request_id: uuid.UUID, body: S.JoinDecisionIn) -> dict[str, Any]:
    community_id = session.scalar(select(CommunityJoinRequest.community_id).where(CommunityJoinRequest.id == request_id))
    if community_id is None:
        raise ApiError("NOT_FOUND")
    access = policy.load_readable(session, actor, community_id=community_id, lock="update", lock_member=True)
    policy.require_moderate(actor, access)
    policy.require_open_for_writes(access.community)
    moderation.require_reason(body.decision, body.reason_code)
    note = S.optional_text(body.note, "note", 500)
    row = _locked(session, request_id)
    approved = body.decision == "APPROVE_JOIN"
    if approved:
        if not is_verified_member(session, row.user_id):
            raise ApiError("INVITATION_NOT_ALLOWED")
        membership.ensure_room(session, access.community)
        membership.admit(session, access.community, row.user_id, allow_removed=True)
    row.status, row.decided_by, row.decided_at = ("APPROVED" if approved else "REJECTED"), actor.user_id, now()
    session.flush()
    if approved:
        membership.close_other_ways_in(session, access.community.id, row.user_id, invitation="ACCEPTED", request="APPROVED")
    moderation.record_action(
        session, actor, access, target_kind="JOIN_REQUEST", join_request_id=row.id, decision=body.decision, previous="PENDING", new=row.status,
        reason_code=body.reason_code, note=note,
    )
    payload: dict[str, Any] = {"user_id": str(row.user_id), "outcome": row.status}
    if approved:
        payload["slug"] = access.community.slug
    events.emit(session, "community.join_request_decided", row.id, payload, aggregate_type="community_join_request")
    return S.join_requests(session, [row])[0]
