"""The deletion record (Security.md 3.7): which accounts are gone, and what is still left to remove outside the database."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class AccountDeletion(Base):
    """One row per deleted account. It holds no name, address or content, and has no foreign key: it must outlive the
    account, also when an older backup is restored and the deletion has to be applied again."""

    __tablename__ = "account_deletions"
    __table_args__ = (Index("ix_account_deletions_unfinished", "next_attempt_at", postgresql_where=text("completed_at IS NULL")),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    # [{"bucket": ..., "key": ...}] still in Storage; emptied once they are gone.
    files: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    auth_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_error: Mapped[str | None] = mapped_column(String(120))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
