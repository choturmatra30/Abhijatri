"""Finish a deletion outside the database: the sign-in account, then the stored files (runs in the scheduler)."""

import logging
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts.models import AccountDeletion
from app.admin import audit
from app.auth.gotrue import GoTrueError, GoTrueUnavailable, get_gotrue
from app.storage import StorageUnavailable, get_storage

logger = logging.getLogger(__name__)

BATCH = 5  # each one waits for other services while the scheduler's transaction is open
LONGEST_WAIT = timedelta(hours=6)
WARN_AFTER = 5


def finish_deletions(session: Session, now: datetime) -> int:
    """Both steps are safe to repeat. A failure is tried again after 2, 4, 8... minutes, for as long as it takes:
    the account is already closed and empty, but the person's address is still with the sign-in provider."""
    due = session.scalars(
        select(AccountDeletion)
        .where(AccountDeletion.completed_at.is_(None), AccountDeletion.next_attempt_at <= now)
        .order_by(AccountDeletion.next_attempt_at)
        .limit(BATCH)
        .with_for_update(skip_locked=True)
    ).all()
    finished = 0
    for record in due:
        problem = _delete_sign_in(record, now) or _delete_files(record)
        record.attempts += 1
        record.last_error = problem
        if problem is None:
            record.completed_at = now
            audit.record(session, actor=None, action="account.deletion_finished", target_type="user", target_id=record.user_id)
            finished += 1
            continue
        record.next_attempt_at = now + min(LONGEST_WAIT, timedelta(minutes=2 ** min(record.attempts, 10)))
        level = logging.ERROR if record.attempts >= WARN_AFTER else logging.WARNING
        logger.log(level, "account deletion not finished after %s attempts: %s", record.attempts, problem)
    session.flush()
    return finished


def _delete_sign_in(record: AccountDeletion, now: datetime) -> str | None:
    if record.auth_deleted_at is not None:
        return None
    try:
        get_gotrue().admin_delete_user(str(record.user_id))
    except GoTrueError as error:
        if error.status != 404:  # 404: an earlier attempt got through
            return f"auth {error.status} {error.code}"[:120]
    except GoTrueUnavailable as error:
        return f"auth unavailable: {error}"[:120]
    record.auth_deleted_at = now
    return None


def _delete_files(record: AccountDeletion) -> str | None:
    buckets: dict[str, list[str]] = defaultdict(list)
    for item in record.files:
        buckets[item["bucket"]].append(item["key"])
    storage = get_storage()
    try:
        for bucket, keys in buckets.items():
            for start in range(0, len(keys), 100):
                storage.delete(keys[start : start + 100], bucket)
    except StorageUnavailable as error:
        return f"storage unavailable: {error}"[:120]
    record.files = []
    return None


JOBS = [("account_deletion", finish_deletions)]
