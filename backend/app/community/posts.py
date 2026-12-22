"""Posts: create, read, edit while waiting, withdraw, accept an answer (Community-Backend 5.3.6 to 5.3.12, 7.3).

A member's first posts in a community wait for a moderator, and so do safety and closure reports, posts with
photos and posts with a phone number. Everything else is published at once.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin import audit, tasks
from app.community import media, moderation, policy
from app.community import schemas as S
from app.community.blocks import blocked_between, not_blocked
from app.community.freshness import date_allowed
from app.community.limits import Meter
from app.community.models import CommunityPost, CommunityReply
from app.community.policy import Access, Actor, invalid
from app.config import get_settings
from app.errors import ApiError
from app.idempotency import fingerprint
from app.tours.policy import dhaka_today, now

ALWAYS_CHECKED = ("SAFETY", "CLOSURE")  # a wrong one can hurt someone


def _check_report_fields(kind: str, subject: str | None, observed_on: date | None) -> None:
    """Subject and date belong to field reports only, and the date must be recent on the Dhaka calendar."""
    problems = S.Problems()
    for field, value in (("report_subject", subject), ("observed_on", observed_on)):
        with problems:
            if kind == "FIELD_REPORT" and value is None:
                raise invalid(field, "REQUIRED")
            if kind != "FIELD_REPORT" and value is not None:
                raise invalid(field)
    problems.check()
    if observed_on is not None and not date_allowed(observed_on, dhaka_today(), get_settings().community_field_report_max_age_days):
        raise ApiError("FIELD_REPORT_DATE_INVALID", field_errors=[{"field": "observed_on", "code": "OUT_OF_RANGE"}])


def _view(session: Session, actor: Actor, access: Access, post: CommunityPost) -> dict[str, Any]:
    return S.posts(session, actor, [post], {access.community.id: access})[0]


def _priority(subject: str | None) -> int:
    return 2 if subject in ALWAYS_CHECKED else 1


def create(session: Session, actor: Actor, meter: Meter, slug: str, body: S.PostCreate) -> tuple[dict[str, Any], int]:
    access = policy.load_readable(session, actor, slug=slug, lock="share", lock_member=True)
    sent = fingerprint({"community": access.community.id, "body": body.model_dump(mode="json", exclude={"client_id"})})
    earlier = session.scalar(select(CommunityPost).where(CommunityPost.author_user_id == actor.user_id, CommunityPost.client_id == body.client_id))
    if earlier is not None:
        if earlier.client_digest != sent:
            raise ApiError("DUPLICATE_CLIENT_ID")
        return _view(session, actor, access, earlier), 200  # the first answer was lost on the way
    member = policy.require_post(actor, access)
    problems = S.Problems()
    with problems:
        title = S.required_text(body.title, "title", 5, 120)
    with problems:
        text = S.required_text(body.body, "body", 20, 4000)
    with problems:
        _check_report_fields(body.kind, body.report_subject, body.observed_on)
    problems.check()
    meter.post()
    waits = (
        member.published_posts < get_settings().community_trusted_after_posts
        or body.report_subject in ALWAYS_CHECKED
        or body.with_images
        or moderation.has_phone_number(f"{title}\n{text}")
    )
    moment = now()
    post = CommunityPost(
        community_id=access.community.id, author_user_id=actor.user_id, client_id=body.client_id, client_digest=sent, kind=body.kind,
        report_subject=body.report_subject, observed_on=body.observed_on, title=title, body=text, language=body.language,
        status="PENDING" if waits else "PUBLISHED", hidden_by_report=False, version=1, created_at=moment, published_at=None if waits else moment,
    )
    session.add(post)
    try:
        session.flush()
    except IntegrityError as error:  # the same client_id sent to two communities at the same moment
        if "uq_community_posts_client" in str(error.orig):
            raise ApiError("DUPLICATE_CLIENT_ID") from None
        raise
    if waits:
        moderation.queue_task(session, moderation.CONTENT_TASK, post.id, _priority(body.report_subject))
    else:
        member.published_posts += 1
        session.flush()
    audit.record(
        session, actor=actor.principal, action="community.post_created", target_type="community_post", target_id=post.id,
        metadata={"community_id": str(access.community.id), "kind": post.kind, "status": post.status},
    )
    return _view(session, actor, access, post), 201


def feed(session: Session, actor: Actor, slug: str, *, kind: str | None, after: str | None, limit: int) -> dict[str, Any]:
    """Published posts, newest first. Moderators see the same feed; hidden content is in their queue."""
    access = policy.load_readable(session, actor, slug=slug)
    query = select(CommunityPost).where(
        CommunityPost.community_id == access.community.id, CommunityPost.status == "PUBLISHED", not_blocked(actor.user_id, CommunityPost.author_user_id)
    )
    if kind is not None:
        query = query.where(CommunityPost.kind == kind)
    position = S.time_cursor(after, "feed")
    if position is not None:
        query = query.where(tuple_(CommunityPost.published_at, CommunityPost.id) < position)
    found = session.scalars(query.order_by(CommunityPost.published_at.desc(), CommunityPost.id.desc()).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor("feed", page[-1].published_at, page[-1].id) if len(found) > limit else None
    return {"items": S.posts(session, actor, page, {access.community.id: access}), "next_cursor": cursor}


def mine(session: Session, actor: Actor, slug: str, *, after: str | None, limit: int) -> dict[str, Any]:
    """The caller's own posts here in every status, so a waiting or rejected one can be found."""
    access = policy.load_readable(session, actor, slug=slug)
    query = select(CommunityPost).where(CommunityPost.author_user_id == actor.user_id, CommunityPost.community_id == access.community.id)
    position = S.time_cursor(after, "my-posts")
    if position is not None:
        query = query.where(tuple_(CommunityPost.created_at, CommunityPost.id) < position)
    found = session.scalars(query.order_by(CommunityPost.created_at.desc(), CommunityPost.id.desc()).limit(limit + 1)).all()
    page = found[:limit]
    cursor = S.encode_cursor("my-posts", page[-1].created_at, page[-1].id) if len(found) > limit else None
    return {"items": S.posts(session, actor, page, {access.community.id: access}), "next_cursor": cursor}


def visible(session: Session, actor: Actor, post_id: uuid.UUID) -> tuple[Access, CommunityPost]:
    """A post this person may open: published ones, and their own in any state. Anything else is a 404."""
    post = session.get(CommunityPost, post_id)
    if post is None:
        raise ApiError("NOT_FOUND")
    access = policy.load_readable(session, actor, community_id=post.community_id)
    if post.author_user_id == actor.user_id:
        return access, post
    if post.status != "PUBLISHED" or blocked_between(session, actor.user_id, post.author_user_id):
        raise ApiError("NOT_FOUND")
    return access, post


def detail(session: Session, actor: Actor, post_id: uuid.UUID) -> dict[str, Any]:
    access, post = visible(session, actor, post_id)
    return _view(session, actor, access, post)


def _locked_own(session: Session, actor: Actor, post_id: uuid.UUID) -> CommunityPost:
    post = session.scalar(select(CommunityPost).where(CommunityPost.id == post_id).with_for_update().execution_options(populate_existing=True))
    if post is None or post.author_user_id != actor.user_id:
        raise ApiError("NOT_FOUND")
    return post


def _own_community(session: Session, actor: Actor, post_id: uuid.UUID) -> uuid.UUID:
    community_id = session.scalar(select(CommunityPost.community_id).where(CommunityPost.id == post_id, CommunityPost.author_user_id == actor.user_id))
    if community_id is None:
        raise ApiError("NOT_FOUND")
    return community_id


def edit_pending(session: Session, actor: Actor, post_id: uuid.UUID, body: S.PostEdit) -> dict[str, Any]:
    access = policy.load_readable(session, actor, community_id=_own_community(session, actor, post_id), lock="share", lock_member=True)
    policy.require_post(actor, access)
    post = _locked_own(session, actor, post_id)
    if post.status != "PENDING":
        raise ApiError("INVALID_TRANSITION")
    policy.check_version(post.version, body.expected_version)
    sent, problems = body.model_fields_set, S.Problems()
    if "title" in sent:
        with problems:
            post.title = S.required_text(body.title, "title", 5, 120)
    if "body" in sent:
        with problems:
            post.body = S.required_text(body.body, "body", 20, 4000)
    if "language" in sent:
        with problems:
            if body.language is None:
                raise invalid("language", "REQUIRED")
            post.language = body.language
    subject = body.report_subject if "report_subject" in sent else post.report_subject
    observed_on = body.observed_on if "observed_on" in sent else post.observed_on
    with problems:
        _check_report_fields(post.kind, subject, observed_on)
    problems.check()
    post.report_subject, post.observed_on = subject, observed_on
    post.version += 1
    session.flush()
    moderation.queue_task(session, moderation.CONTENT_TASK, post.id, _priority(subject))  # stays open, or moves up
    audit.record(
        session, actor=actor.principal, action="community.post_edited", target_type="community_post", target_id=post.id,
        metadata={"fields": sorted(sent - {"expected_version"}), "version": post.version},
    )
    return _view(session, actor, access, post)


def withdraw(session: Session, actor: Actor, post_id: uuid.UUID, body: S.VersionIn) -> dict[str, Any]:
    """People can always take their own words down: also unverified, muted, gone from the community or after it
    was archived. An open report stays for staff; the pre-publication task is cancelled."""
    community_id = _own_community(session, actor, post_id)
    community = policy.lock_community(session, community_id, "share")
    if community is None:
        raise ApiError("NOT_FOUND")
    post = _locked_own(session, actor, post_id)
    if post.status not in ("PENDING", "PUBLISHED"):
        raise ApiError("INVALID_TRANSITION")
    policy.check_version(post.version, body.expected_version)
    set_withdrawn(session, post)
    audit.record(session, actor=actor.principal, action="community.post_withdrawn", target_type="community_post", target_id=post.id, metadata={"community_id": str(community_id)})
    return _view(session, actor, Access(community, policy.membership_row(session, community_id, actor.user_id)), post)


def set_withdrawn(session: Session, post: CommunityPost) -> None:
    post.status = "WITHDRAWN"
    post.version += 1
    media.remove_all(session, post.id)
    session.flush()
    tasks.cancel_open_tasks(session, post.id, task_type=moderation.CONTENT_TASK)


def accept_reply(session: Session, actor: Actor, post_id: uuid.UUID, body: S.AcceptedReplyIn) -> dict[str, Any]:
    access = policy.load_readable(session, actor, community_id=_own_community(session, actor, post_id), lock="share")
    policy.require_open_for_writes(access.community)
    post = _locked_own(session, actor, post_id)
    if post.kind != "QUESTION" or post.status != "PUBLISHED":
        raise ApiError("INVALID_TRANSITION")
    policy.check_version(post.version, body.expected_version)
    if body.reply_id is not None:
        reply = session.scalar(select(CommunityReply.id).where(CommunityReply.id == body.reply_id, CommunityReply.post_id == post.id, CommunityReply.status == "PUBLISHED"))
        if reply is None:
            raise invalid("reply_id")
    post.accepted_reply_id = body.reply_id
    post.version += 1
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.answer_accepted", target_type="community_post", target_id=post.id,
        metadata={"reply_id": str(body.reply_id) if body.reply_id else None},
    )
    return _view(session, actor, access, post)

