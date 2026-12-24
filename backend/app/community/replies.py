"""Replies: one level under a post, published at once (Community-Backend 5.3.13, 5.3.14; D-06).

A reply cannot be edited. Its author can withdraw it.
"""

import uuid
from typing import Any

from sqlalchemy import exists, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin import audit
from app.community import policy, posts
from app.community import schemas as S
from app.community.blocks import blocked_between, not_blocked
from app.community.limits import Meter
from app.community.models import CommunityPost, CommunityReply
from app.community.policy import Access, Actor
from app.errors import ApiError
from app.idempotency import fingerprint
from app.notify import events
from app.tours.policy import feature_on, now

ANSWER_NOTICE = "community_answer_notice"  # #213: off until FEATURE_FLAGS lists it (CD-4 allows no reply notices)


def _view(session: Session, actor: Actor, access: Access, post: CommunityPost, reply: CommunityReply) -> dict[str, Any]:
    return S.replies(session, actor, [reply], {access.community.id: access}, {post.id: post})[0]


def listing(session: Session, actor: Actor, post_id: uuid.UUID, *, after: str | None, limit: int) -> dict[str, Any]:
    """Published replies, oldest first, without anyone blocked either way."""
    access, post = posts.visible(session, actor, post_id)
    query = select(CommunityReply).where(CommunityReply.post_id == post.id, CommunityReply.status == "PUBLISHED", not_blocked(actor.user_id, CommunityReply.author_user_id))
    position = S.time_cursor(after, "replies")
    if position is not None:
        query = query.where(tuple_(CommunityReply.published_at, CommunityReply.id) > position)
    found = session.scalars(query.order_by(CommunityReply.published_at, CommunityReply.id).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor("replies", page[-1].published_at, page[-1].id) if len(found) > limit else None
    return {"items": S.replies(session, actor, page, {access.community.id: access}, {post.id: post}), "next_cursor": cursor}


def create(session: Session, actor: Actor, meter: Meter, post_id: uuid.UUID, body: S.ReplyCreate) -> tuple[dict[str, Any], int]:
    community_id = session.scalar(select(CommunityPost.community_id).where(CommunityPost.id == post_id))
    if community_id is None:
        raise ApiError("NOT_FOUND")
    access = policy.load_readable(session, actor, community_id=community_id, lock="share", lock_member=True)
    post = session.scalar(select(CommunityPost).where(CommunityPost.id == post_id).with_for_update(read=True).execution_options(populate_existing=True))
    if post is None or (post.status != "PUBLISHED" and post.author_user_id != actor.user_id):
        raise ApiError("NOT_FOUND")
    sent = fingerprint({"post": post_id, "body": body.body})
    earlier = session.scalar(select(CommunityReply).where(CommunityReply.author_user_id == actor.user_id, CommunityReply.client_id == body.client_id))
    if earlier is not None:
        if earlier.client_digest != sent:
            raise ApiError("DUPLICATE_CLIENT_ID")
        return _view(session, actor, access, post, earlier), 200
    policy.require_post(actor, access)
    if blocked_between(session, actor.user_id, post.author_user_id):
        raise ApiError("BLOCKED_BY_AUTHOR")
    if post.status != "PUBLISHED":
        raise ApiError("INVALID_TRANSITION")
    text = S.required_text(body.body, "body", 2, 2000)
    meter.reply()
    moment = now()
    reply = CommunityReply(
        post_id=post.id, author_user_id=actor.user_id, client_id=body.client_id, client_digest=sent, body=text, status="PUBLISHED",
        hidden_by_report=False, version=1, created_at=moment, published_at=moment,
    )
    session.add(reply)
    try:
        session.flush()
    except IntegrityError as error:
        if "uq_community_replies_client" in str(error.orig):
            raise ApiError("DUPLICATE_CLIENT_ID") from None
        raise
    audit.record(
        session, actor=actor.principal, action="community.reply_created", target_type="community_reply", target_id=reply.id,
        metadata={"post_id": str(post.id), "community_id": str(community_id)},
    )
    _tell_asker(session, access, post, reply)
    return _view(session, actor, access, post, reply), 201


def _tell_asker(session: Session, access: Access, post: CommunityPost, reply: CommunityReply) -> None:
    """#213: one in-app notice per question, for the first reply by somebody else. Later replies send nothing."""
    asker = post.author_user_id
    if not feature_on(ANSWER_NOTICE) or post.kind != "QUESTION" or asker is None or asker == reply.author_user_id:
        return
    by_others = exists().where(CommunityReply.post_id == post.id, CommunityReply.id != reply.id, CommunityReply.author_user_id.is_distinct_from(asker))
    if session.scalar(select(by_others)):
        return
    if access.is_private:
        row = policy.membership_row(session, access.community.id, asker)
        if row is None or row.status not in policy.PRESENT:
            return  # the asker left: the link would be a 404
    events.emit(
        session, "community.question_answered", post.id, {"user_id": str(asker), "post_id": str(post.id)},
        aggregate_type="community_post", dedupe_key=f"community.question_answered:{post.id}",
    )


def withdraw(session: Session, actor: Actor, reply_id: uuid.UUID, body: S.VersionIn) -> dict[str, Any]:
    """Like a post: always possible for the author. Open reports stay for staff."""
    place = session.execute(
        select(CommunityPost.community_id, CommunityReply.post_id)
        .join(CommunityPost, CommunityPost.id == CommunityReply.post_id)
        .where(CommunityReply.id == reply_id, CommunityReply.author_user_id == actor.user_id)
    ).first()
    if place is None:
        raise ApiError("NOT_FOUND")
    community = policy.lock_community(session, place.community_id, "share")
    post = session.get(CommunityPost, place.post_id)
    reply = session.scalar(select(CommunityReply).where(CommunityReply.id == reply_id).with_for_update().execution_options(populate_existing=True))
    if community is None or post is None or reply is None or reply.author_user_id != actor.user_id:
        raise ApiError("NOT_FOUND")
    if reply.status != "PUBLISHED":
        raise ApiError("INVALID_TRANSITION")
    policy.check_version(reply.version, body.expected_version)
    reply.status = "WITHDRAWN"
    reply.version += 1
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.reply_withdrawn", target_type="community_reply", target_id=reply.id,
        metadata={"post_id": str(post.id), "community_id": str(community.id)},
    )
    return _view(session, actor, Access(community, policy.membership_row(session, community.id, actor.user_id)), post, reply)
