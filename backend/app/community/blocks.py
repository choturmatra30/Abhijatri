"""Blocks (Community-Backend 3.2, conflict C2): one list per person in ``user_blocks``, shared with Tours.

A block hides both people's content from each other everywhere in the Community and stops replies and invitations
between them. Nobody is told that they were blocked. Moderation queues ignore blocks.
"""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, and_, exists, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.admin import audit
from app.auth.validation import DELETED_MEMBER
from app.community.policy import Actor
from app.community.schemas import iso
from app.errors import ApiError
from app.models import User
from app.names import public_name
from app.tours.models import UserBlock


def blocked_between(session: Session, a: uuid.UUID, b: uuid.UUID | None) -> bool:
    if b is None:
        return False
    return bool(
        session.scalar(
            select(exists().where(or_(
                and_(UserBlock.blocker_id == a, UserBlock.blocked_id == b),
                and_(UserBlock.blocker_id == b, UserBlock.blocked_id == a),
            )))
        )
    )


def blocked_ids(session: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    """Everyone this person blocked or was blocked by."""
    rows = session.execute(select(UserBlock.blocker_id, UserBlock.blocked_id).where(or_(UserBlock.blocker_id == user_id, UserBlock.blocked_id == user_id)))
    return {blocked if blocker == user_id else blocker for blocker, blocked in rows}


def not_blocked(viewer_id: uuid.UUID, author_column: Any) -> ColumnElement[bool]:
    """A filter for lists: leaves out authors blocked either way. Content of a deleted account stays (no author)."""
    return ~or_(
        exists().where(UserBlock.blocker_id == viewer_id, UserBlock.blocked_id == author_column),
        exists().where(UserBlock.blocked_id == viewer_id, UserBlock.blocker_id == author_column),
    )


def block(session: Session, actor: Actor, other_id: uuid.UUID) -> dict[str, Any]:
    if other_id == actor.user_id or session.get(User, other_id) is None:
        raise ApiError("NOT_FOUND")
    added = session.scalar(insert(UserBlock).values(blocker_id=actor.user_id, blocked_id=other_id).on_conflict_do_nothing().returning(UserBlock.blocked_id))
    if added is not None:
        audit.record(session, actor=None, action="block.created", target_type="user", target_id=other_id, metadata={"by": str(actor.user_id)})
    return {"blocked": True}


def unblock(session: Session, actor: Actor, other_id: uuid.UUID) -> dict[str, Any]:
    row = session.get(UserBlock, (actor.user_id, other_id))
    if row is not None:
        session.delete(row)
        audit.record(session, actor=None, action="block.removed", target_type="user", target_id=other_id, metadata={"by": str(actor.user_id)})
    return {"blocked": False}


def listing(session: Session, actor: Actor) -> dict[str, Any]:
    rows = session.execute(
        select(UserBlock, User.display_name).join(User, User.id == UserBlock.blocked_id).where(UserBlock.blocker_id == actor.user_id).order_by(UserBlock.created_at.desc(), UserBlock.blocked_id)
    )
    return {"items": [{"user_id": str(row.blocked_id), "display_name": public_name(name, DELETED_MEMBER), "created_at": iso(row.created_at)} for row, name in rows]}
