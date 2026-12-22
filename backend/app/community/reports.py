"""Reports on posts and replies, and the automatic hide (Community-Backend 5.3.16, 7.7).

A privacy, harassment or safety report hides published content at once, until a person decides. Once a moderator has
restored something, a new report no longer hides it: it only goes to the top of the queue. Otherwise one person could
keep content down for ever by reporting it again after each decision.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import report_reasons
from app.admin import audit
from app.community import moderation, policy
from app.community import schemas as S
from app.community.blocks import blocked_between
from app.community.limits import Meter
from app.community.models import (
    CommunityModerationAction,
    CommunityPost,
    CommunityReply,
    CommunityReport,
)
from app.community.policy import Actor, invalid
from app.community.schemas import Content
from app.errors import ApiError
from app.tours.policy import now


def create(session: Session, actor: Actor, meter: Meter, body: S.ReportCreate) -> dict[str, Any]:
    found = moderation.find_content(session, body.target_kind, body.target_id)
    if found is None:
        raise ApiError("NOT_FOUND")
    community_id = found[0]
    policy.load_readable(session, actor, community_id=community_id, lock="share")
    is_post = body.target_kind == "POST"
    column = CommunityReport.post_id if is_post else CommunityReport.reply_id
    item = moderation.lock_content(session, body.target_kind, body.target_id)
    mine = session.scalar(select(CommunityReport.id).where(CommunityReport.reporter_user_id == actor.user_id, column == body.target_id, CommunityReport.status == "OPEN"))
    if mine is not None:  # under the lock, and before the visibility check: their own report may have hidden it
        raise ApiError("DUPLICATE_OPEN_REPORT")
    _require_visible(session, actor, item)
    reason = report_reasons.normalise(body.reason)
    if reason is None:
        raise invalid("reason")
    details = S.optional_text(body.details, "details", 1000)
    meter.report()
    report = CommunityReport(
        community_id=community_id, target_kind=body.target_kind, post_id=item.id if is_post else None, reply_id=None if is_post else item.id,
        reporter_user_id=actor.user_id, reason=reason, details=details, status="OPEN", created_at=now(),
    )
    session.add(report)
    try:
        session.flush()
    except IntegrityError as error:
        if "uq_community_reports_open" in str(error.orig):
            raise ApiError("DUPLICATE_OPEN_REPORT") from None
        raise
    moderation.queue_task(session, moderation.REPORT_TASK, item.id, report_reasons.priority(reason))
    target_type = f"community_{body.target_kind.lower()}"
    audit.record(
        session, actor=actor.principal, action="community.report_created", target_type=target_type, target_id=item.id,
        reason=reason, metadata={"report_id": str(report.id), "community_id": str(community_id)},
    )
    if reason in moderation.SERIOUS and not _restored_before(session, item):
        item.status, item.hidden_by_report = "HIDDEN", True
        item.version += 1
        session.flush()
        audit.record(session, actor=None, action="community.auto_hidden", target_type=target_type, target_id=item.id, reason=reason, metadata={"report_id": str(report.id)})
    return {"id": str(report.id), "status": report.status}


def _require_visible(session: Session, actor: Actor, item: Content) -> None:
    """Only published content can be reported, by someone who can see it."""
    if item.status != "PUBLISHED" or blocked_between(session, actor.user_id, item.author_user_id):
        raise ApiError("NOT_FOUND")
    if isinstance(item, CommunityReply):
        post = session.get(CommunityPost, item.post_id)
        if post is None or blocked_between(session, actor.user_id, post.author_user_id):
            raise ApiError("NOT_FOUND")
        if post.status != "PUBLISHED" and post.author_user_id != actor.user_id:
            raise ApiError("NOT_FOUND")


def _restored_before(session: Session, item: Content) -> bool:
    column = CommunityModerationAction.post_id if isinstance(item, CommunityPost) else CommunityModerationAction.reply_id
    return session.scalar(select(CommunityModerationAction.id).where(column == item.id, CommunityModerationAction.decision == "RESTORE").limit(1)) is not None
