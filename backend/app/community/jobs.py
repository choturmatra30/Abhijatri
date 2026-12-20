"""Time-based work (Community-Backend 7.11, 8.5).

``JOBS`` run in the scheduler every minute. ``tombstone_rejected`` and ``purge_media`` are part of the daily
retention job. Every one is safe to run twice and skips rows another run or a request is holding.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin import audit
from app.community import invitations, media, policy
from app.community.models import (
    CommunityInvitation,
    CommunityMembership,
    CommunityModerationAction,
    CommunityPost,
    CommunityReply,
)
from app.config import get_settings
from app.models import Appeal
from app.services import appeal_deadline
from app.storage import StorageClient, StorageUnavailable

logger = logging.getLogger(__name__)

BATCH = 500
REMOVED_TEXT = "[removed]"
OPEN_APPEAL = ("received", "in_review")


def invitation_expiry(session: Session, now: datetime) -> int:
    if not policy.enabled():
        return 0
    due = session.scalars(
        select(CommunityInvitation).where(CommunityInvitation.status == "PENDING", CommunityInvitation.expires_at <= now)
        .order_by(CommunityInvitation.expires_at).limit(BATCH).with_for_update(skip_locked=True)
    ).all()
    for invitation in due:
        invitations.expire(session, invitation)
    return len(due)


def mute_expiry(session: Session, now: datetime) -> int:
    if not policy.enabled():
        return 0
    due = session.scalars(
        select(CommunityMembership).where(CommunityMembership.status == "MUTED", CommunityMembership.muted_until <= now)
        .order_by(CommunityMembership.muted_until).limit(BATCH).with_for_update(skip_locked=True)
    ).all()
    return sum(policy.clear_expired_mute(session, row, now) for row in due)


JOBS = [
    ("community_invitation_expiry", invitation_expiry),
    ("community_mute_expiry", mute_expiry),
]


def tombstone_rejected(sessions: Callable[[], Session], now: datetime) -> int:
    """Erase the text and photos of rejected posts and replies once the appeal window has closed. The row stays, so
    the decision history still has its subject. An open appeal keeps the text until it is decided."""
    days = get_settings().community_appeal_days
    erased = 0
    for model, column, target_type in (
        (CommunityPost, CommunityModerationAction.post_id, "community_post"),
        (CommunityReply, CommunityModerationAction.reply_id, "community_reply"),
    ):
        table: Any = model
        with sessions() as session:
            due: list[uuid.UUID] = list(
                session.scalars(
                    select(table.id).where(table.status == "REJECTED", table.tombstoned_at.is_(None), table.decided_at < now - timedelta(days=days)).order_by(table.decided_at).limit(BATCH)
                )
            )
        for item_id in due:
            with sessions() as session:
                item = session.scalar(select(table).where(table.id == item_id).with_for_update(skip_locked=True))
                if item is None or item.status != "REJECTED" or item.tombstoned_at is not None or item.decided_at is None:
                    continue
                if appeal_deadline(item.decided_at, days) >= now or _appealed(session, column, item_id):
                    continue
                item.body, item.tombstoned_at = None, now
                if isinstance(item, CommunityPost):
                    item.title = REMOVED_TEXT  # the title can carry the same personal details as the body
                    media.remove_all(session, item.id)
                session.flush()
                audit.record(session, actor=None, action="retention.community_tombstoned", target_type=target_type, target_id=item_id)
                session.commit()
                erased += 1
    return erased


def _appealed(session: Session, column: Any, item_id: uuid.UUID) -> bool:
    query = (
        select(Appeal.id)
        .join(CommunityModerationAction, CommunityModerationAction.id == Appeal.community_action_id)
        .where(column == item_id, Appeal.state.in_(OPEN_APPEAL))
        .limit(1)
    )
    return session.scalar(query) is not None


def purge_media(sessions: Callable[[], Session], storage: StorageClient, now: datetime) -> int:
    """Delete the stored files of photos that were removed, erased or never finished."""
    total = 0
    while True:
        with sessions() as session:
            try:
                done = media.delete_files(session, storage, now)
            except StorageUnavailable:
                logger.warning("community photo purge postponed: storage unavailable")
                return total
            session.commit()
        total += done
        if done == 0:
            return total
