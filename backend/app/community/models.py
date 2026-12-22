"""Every ``community_*`` table (Community-Backend 4).

Blocks are not here: the Community uses the existing ``user_blocks`` (conflict C2). Authors of posts and
replies are nullable because a deleted account is anonymised (CD-5): the text stays, the person is removed.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    DDL,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import utcnow
from app.report_reasons import REASONS

KINDS = ("DESTINATION", "TOPIC", "PRIVATE")
ROLES = ("OWNER", "MODERATOR", "MEMBER")
MEMBER_STATUSES = ("ACTIVE", "MUTED", "LEFT", "REMOVED")
INVITATION_STATUSES = ("PENDING", "ACCEPTED", "DECLINED", "REVOKED", "EXPIRED")
JOIN_STATUSES = ("PENDING", "APPROVED", "REJECTED", "WITHDRAWN")
POST_KINDS = ("QUESTION", "TIP", "FIELD_REPORT")
REPORT_SUBJECTS = ("ROAD", "WEATHER", "CROWD", "PRICE", "CLOSURE", "SAFETY")
LANGUAGES = ("BN", "EN", "MIXED")
CONTENT_STATUSES = ("PENDING", "PUBLISHED", "HIDDEN", "REJECTED", "WITHDRAWN", "DELETED")
DECISIONS = (
    "PUBLISH", "REJECT", "HIDE", "RESTORE", "DELETE", "MUTE", "UNMUTE", "REMOVE_MEMBER",
    "APPROVE_JOIN", "REJECT_JOIN", "ARCHIVE",
)
TARGET_KINDS = ("POST", "REPLY", "MEMBERSHIP", "JOIN_REQUEST", "COMMUNITY")
PROMOTION_TARGETS = ("ADVISORY_CANDIDATE", "PRICE_CANDIDATE")

_Uuid = UUID(as_uuid=True)
_Time = DateTime(timezone=True)


def _in(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{value}'" for value in values) + ")"


class Community(Base):
    __tablename__ = "communities"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_communities_slug"),
        CheckConstraint("slug ~ '^[a-z0-9][a-z0-9-]{2,59}$'", name="ck_communities_slug"),
        CheckConstraint(f"kind IN {_in(KINDS)}", name="ck_communities_kind"),
        CheckConstraint("status IN ('ACTIVE', 'ARCHIVED')", name="ck_communities_status"),
        CheckConstraint("name_bn IS NOT NULL OR name_en IS NOT NULL", name="ck_communities_name"),
        CheckConstraint(
            "(kind = 'DESTINATION' AND destination_id IS NOT NULL) OR (kind = 'TOPIC' AND destination_id IS NULL) OR kind = 'PRIVATE'",
            name="ck_communities_destination",
        ),
        CheckConstraint("kind = 'PRIVATE' OR share_token_digest IS NULL", name="ck_communities_share_private"),
        CheckConstraint("(share_token_digest IS NULL) = (share_token_key_id IS NULL)", name="ck_communities_share_key_pair"),
        CheckConstraint("version >= 1", name="ck_communities_version"),
        Index("uq_communities_destination", "destination_id", unique=True, postgresql_where=text("kind = 'DESTINATION'")),
        Index("ix_communities_open_list", "status", "kind", "name_en", postgresql_where=text("kind <> 'PRIVATE'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(60), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    destination_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("destinations.id", ondelete="RESTRICT"))
    name_bn: Mapped[str | None] = mapped_column(String(80))
    name_en: Mapped[str | None] = mapped_column(String(80))
    description_bn: Mapped[str | None] = mapped_column(String(300))
    description_en: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="ACTIVE", server_default="ACTIVE")
    # Only a keyed digest of the share token is stored, with the id of the key that made it (receipt pattern).
    share_token_digest: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    share_token_key_id: Mapped[str | None] = mapped_column(String(16))
    share_rotated_at: Mapped[datetime | None] = mapped_column(_Time)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(_Time)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())


class CommunityMembership(Base):
    """One row per person and community; leaving and coming back reuse it."""

    __tablename__ = "community_memberships"
    __table_args__ = (
        PrimaryKeyConstraint("community_id", "user_id", name="community_memberships_pkey"),
        CheckConstraint(f"role IN {_in(ROLES)}", name="ck_community_memberships_role"),
        CheckConstraint(f"status IN {_in(MEMBER_STATUSES)}", name="ck_community_memberships_status"),
        # A mute survives leaving, so leaving and joining again does not end it.
        CheckConstraint("muted_until IS NULL OR status IN ('MUTED', 'LEFT')", name="ck_community_memberships_mute"),
        CheckConstraint("status <> 'MUTED' OR muted_until IS NOT NULL", name="ck_community_memberships_muted_until"),
        CheckConstraint("published_posts >= 0", name="ck_community_memberships_published"),
        Index(
            "uq_community_one_owner", "community_id", unique=True,
            postgresql_where=text("role = 'OWNER' AND status IN ('ACTIVE', 'MUTED')"),
        ),
        Index("ix_community_memberships_user", "user_id", "status"),
        Index("ix_community_memberships_active", "community_id", "status"),
        Index("ix_community_memberships_mute_expiry", "muted_until", postgresql_where=text("status = 'MUTED'")),
    )

    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, default="MEMBER", server_default="MEMBER")
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="ACTIVE", server_default="ACTIVE")
    published_posts: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")
    joined_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    role_since: Mapped[datetime | None] = mapped_column(_Time)  # when the current role was given (CD-5 handover order)
    muted_until: Mapped[datetime | None] = mapped_column(_Time)
    left_at: Mapped[datetime | None] = mapped_column(_Time)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")


class CommunityInvitation(Base):
    __tablename__ = "community_invitations"
    __table_args__ = (
        CheckConstraint(f"status IN {_in(INVITATION_STATUSES)}", name="ck_community_invitations_status"),
        CheckConstraint("expires_at > created_at", name="ck_community_invitations_expiry"),
        Index(
            "uq_community_invitations_pending", "community_id", "invitee_user_id", unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("ix_community_invitations_invitee", "invitee_user_id", "status", text("created_at DESC")),
        Index("ix_community_invitations_expiry", "expires_at", postgresql_where=text("status = 'PENDING'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    invitee_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    invited_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="PENDING", server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(_Time, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(_Time)


class CommunityJoinRequest(Base):
    __tablename__ = "community_join_requests"
    __table_args__ = (
        CheckConstraint(f"status IN {_in(JOIN_STATUSES)}", name="ck_community_join_requests_status"),
        Index(
            "uq_community_join_requests_pending", "community_id", "user_id", unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("ix_community_join_requests_queue", "community_id", "status", "created_at"),
        Index("ix_community_join_requests_user", "user_id", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    message: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="PENDING", server_default="PENDING")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(_Time)


class CommunityPost(Base):
    __tablename__ = "community_posts"
    __table_args__ = (
        CheckConstraint(f"kind IN {_in(POST_KINDS)}", name="ck_community_posts_kind"),
        CheckConstraint(f"report_subject IN {_in(REPORT_SUBJECTS)}", name="ck_community_posts_subject"),
        CheckConstraint(
            "(kind = 'FIELD_REPORT') = (report_subject IS NOT NULL) AND (kind = 'FIELD_REPORT') = (observed_on IS NOT NULL)",
            name="ck_community_posts_field_report",
        ),
        CheckConstraint(f"language IN {_in(LANGUAGES)}", name="ck_community_posts_language"),
        CheckConstraint(f"status IN {_in(CONTENT_STATUSES)}", name="ck_community_posts_status"),
        CheckConstraint("status <> 'PUBLISHED' OR published_at IS NOT NULL", name="ck_community_posts_published_at"),
        CheckConstraint("kind = 'QUESTION' OR accepted_reply_id IS NULL", name="ck_community_posts_accepted"),
        CheckConstraint("body IS NOT NULL OR tombstoned_at IS NOT NULL", name="ck_community_posts_body"),
        UniqueConstraint("author_user_id", "client_id", name="uq_community_posts_client"),
        Index("ix_community_posts_feed", "community_id", "status", text("published_at DESC"), text("id DESC")),
        Index(
            "ix_community_posts_feed_kind", "community_id", "kind", text("published_at DESC"), text("id DESC"),
            postgresql_where=text("status = 'PUBLISHED'"),
        ),
        Index("ix_community_posts_author", "author_user_id", "community_id", text("created_at DESC"), text("id DESC")),
        Index("ix_community_posts_queue", "community_id", "created_at", postgresql_where=text("status = 'PENDING'")),
        Index(
            "ix_community_posts_retention", "decided_at",
            postgresql_where=text("status = 'REJECTED' AND tombstoned_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))  # null: deleted account
    client_id: Mapped[uuid.UUID] = mapped_column(_Uuid, nullable=False)
    client_digest: Mapped[str] = mapped_column(String(64), nullable=False)  # what was sent, to tell a retry from a reuse
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    report_subject: Mapped[str | None] = mapped_column(String(8))
    observed_on: Mapped[date | None] = mapped_column(Date)
    title: Mapped[str] = mapped_column(String(480), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(5), nullable=False)
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="PENDING", server_default="PENDING")
    hidden_by_report: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    accepted_reply_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "community_replies.id", name="fk_community_posts_accepted_reply", ondelete="SET NULL",
            deferrable=True, initially="DEFERRED", use_alter=True,
        )
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(_Time)
    decided_at: Mapped[datetime | None] = mapped_column(_Time)
    tombstoned_at: Mapped[datetime | None] = mapped_column(_Time)


class CommunityReply(Base):
    """One level only: a reply belongs to a post and never to another reply."""

    __tablename__ = "community_replies"
    __table_args__ = (
        CheckConstraint(f"status IN {_in(CONTENT_STATUSES)}", name="ck_community_replies_status"),
        CheckConstraint("status <> 'PUBLISHED' OR published_at IS NOT NULL", name="ck_community_replies_published_at"),
        CheckConstraint("body IS NOT NULL OR tombstoned_at IS NOT NULL", name="ck_community_replies_body"),
        UniqueConstraint("author_user_id", "client_id", name="uq_community_replies_client"),
        Index("ix_community_replies_thread", "post_id", "status", "published_at", "id"),
        Index("ix_community_replies_count", "post_id", postgresql_where=text("status = 'PUBLISHED'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("community_posts.id", ondelete="RESTRICT"), nullable=False)
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    client_id: Mapped[uuid.UUID] = mapped_column(_Uuid, nullable=False)
    client_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="PUBLISHED", server_default="PUBLISHED")
    hidden_by_report: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(_Time)
    decided_at: Mapped[datetime | None] = mapped_column(_Time)
    tombstoned_at: Mapped[datetime | None] = mapped_column(_Time)


class CommunityMedia(Base):
    """A photo on a post. Same pipeline and states as ``review_media``; images only, three per post."""

    __tablename__ = "community_media"
    __table_args__ = (
        CheckConstraint("kind = 'image'", name="ck_community_media_kind"),
        CheckConstraint("state IN ('awaiting_upload', 'pending', 'approved', 'rejected', 'removed')", name="ck_community_media_state"),
        CheckConstraint("ownership_declared", name="ck_community_media_ownership"),
        CheckConstraint("state IN ('awaiting_upload', 'removed') OR processed_key IS NOT NULL", name="ck_community_media_processed"),
        Index("ix_community_media_post", "post_id", "position"),
        Index(
            "ix_community_media_cleanup", "created_at",
            postgresql_where=text("state IN ('awaiting_upload', 'removed') AND files_deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False)
    uploader_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(8), nullable=False, default="image", server_default="image")
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="awaiting_upload", server_default="awaiting_upload")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    content_type: Mapped[str] = mapped_column(String(40), nullable=False)
    quarantine_key: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)
    processed_key: Mapped[str | None] = mapped_column(String(300), unique=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    alt_text: Mapped[str] = mapped_column(String(250), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(300))
    ownership_declared: Mapped[bool] = mapped_column(Boolean, nullable=False)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(_Time)
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    uploaded_at: Mapped[datetime | None] = mapped_column(_Time)
    # Files of a removed photo are deleted by the daily job, after the decision has committed.
    files_deleted_at: Mapped[datetime | None] = mapped_column(_Time)


class CommunityReport(Base):
    """A member's report on a post or reply. Reporter identity is shown to staff only."""

    __tablename__ = "community_reports"
    __table_args__ = (
        CheckConstraint(
            "(target_kind = 'POST' AND post_id IS NOT NULL AND reply_id IS NULL) OR "
            "(target_kind = 'REPLY' AND reply_id IS NOT NULL AND post_id IS NULL)",
            name="ck_community_reports_target",
        ),
        CheckConstraint(f"reason IN {_in(REASONS)}", name="ck_community_reports_reason"),
        CheckConstraint("status IN ('OPEN', 'ACTIONED', 'DISMISSED')", name="ck_community_reports_status"),
        Index(
            "uq_community_reports_open_post", "reporter_user_id", "post_id", unique=True,
            postgresql_where=text("status = 'OPEN' AND post_id IS NOT NULL"),
        ),
        Index(
            "uq_community_reports_open_reply", "reporter_user_id", "reply_id", unique=True,
            postgresql_where=text("status = 'OPEN' AND reply_id IS NOT NULL"),
        ),
        Index("ix_community_reports_queue", "community_id", "status", "created_at"),
        Index("ix_community_reports_post", "post_id", postgresql_where=text("status = 'OPEN'")),
        Index("ix_community_reports_reply", "reply_id", postgresql_where=text("status = 'OPEN'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    target_kind: Mapped[str] = mapped_column(String(5), nullable=False)
    post_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("community_posts.id", ondelete="RESTRICT"))
    reply_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("community_replies.id", ondelete="RESTRICT"))
    reporter_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="OPEN", server_default="OPEN")
    # A community moderator handled this serious report; it stays OPEN until staff decide it too.
    community_decided_at: Mapped[datetime | None] = mapped_column(_Time)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(_Time)
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())


class CommunityModerationAction(Base):
    """Every decision by a person with an authority. Append-only, written with its audit event."""

    __tablename__ = "community_moderation_actions"
    __table_args__ = (
        CheckConstraint(f"target_kind IN {_in(TARGET_KINDS)}", name="ck_cma_target_kind"),
        CheckConstraint(
            "(post_id IS NOT NULL) = (target_kind = 'POST') AND (reply_id IS NOT NULL) = (target_kind = 'REPLY') AND "
            "(member_user_id IS NOT NULL) = (target_kind = 'MEMBERSHIP') AND (join_request_id IS NOT NULL) = (target_kind = 'JOIN_REQUEST')",
            name="ck_cma_target",
        ),
        CheckConstraint("actor_authority IN ('COMMUNITY_ROLE', 'PLATFORM_ROLE')", name="ck_cma_authority"),
        CheckConstraint(f"decision IN {_in(DECISIONS)}", name="ck_cma_decision"),
        Index("ix_cma_community", "community_id", text("created_at DESC")),
        Index("ix_cma_post", "post_id"),
        Index("ix_cma_reply", "reply_id"),
        Index("ix_cma_member", "member_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    community_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communities.id", ondelete="RESTRICT"), nullable=False)
    target_kind: Mapped[str] = mapped_column(String(12), nullable=False)
    post_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("community_posts.id", ondelete="RESTRICT"))
    reply_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("community_replies.id", ondelete="RESTRICT"))
    member_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    join_request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("community_join_requests.id", ondelete="RESTRICT"))
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    actor_authority: Mapped[str] = mapped_column(String(14), nullable=False)
    decision: Mapped[str] = mapped_column(String(13), nullable=False)
    previous_state: Mapped[str] = mapped_column(String(12), nullable=False)
    new_state: Mapped[str] = mapped_column(String(12), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(60), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    report_id: Mapped[uuid.UUID | None] = mapped_column(_Uuid)
    task_id: Mapped[uuid.UUID | None] = mapped_column(_Uuid)
    request_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())


class CommunityPromotion(Base):
    """Staff offer a field report as a candidate. It never creates an advisory or a price by itself."""

    __tablename__ = "community_promotions"
    __table_args__ = (
        CheckConstraint(f"target IN {_in(PROMOTION_TARGETS)}", name="ck_community_promotions_target"),
        CheckConstraint("status IN ('OPEN', 'ACCEPTED', 'DECLINED')", name="ck_community_promotions_status"),
        CheckConstraint("status <> 'ACCEPTED' OR result_ref IS NOT NULL", name="ck_community_promotions_result"),
        Index("uq_community_promotions_open", "post_id", "target", unique=True, postgresql_where=text("status = 'OPEN'")),
        Index("ix_community_promotions_list", "status", text("created_at DESC"), text("id DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(_Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("community_posts.id", ondelete="RESTRICT"), nullable=False)
    promoted_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    target: Mapped[str] = mapped_column(String(18), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="OPEN", server_default="OPEN")
    result_ref: Mapped[str | None] = mapped_column(String(120))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(_Time, nullable=False, default=utcnow, server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(_Time)


# The database refuses UPDATE, DELETE and TRUNCATE on decisions. Migration 0028 installs the same statements.
ACTIONS_TABLE = "community_moderation_actions"
APPEND_ONLY_FUNCTION = (
    "CREATE OR REPLACE FUNCTION community_moderation_actions_are_append_only() RETURNS trigger SET search_path = '' AS $$ "
    "BEGIN RAISE EXCEPTION 'community_moderation_actions is append-only'; END; $$ LANGUAGE plpgsql"
)
APPEND_ONLY_TRIGGERS = (
    f"CREATE TRIGGER {ACTIONS_TABLE}_no_change BEFORE UPDATE OR DELETE ON {ACTIONS_TABLE} "
    "FOR EACH ROW EXECUTE FUNCTION community_moderation_actions_are_append_only()",
    f"CREATE TRIGGER {ACTIONS_TABLE}_no_truncate BEFORE TRUNCATE ON {ACTIONS_TABLE} "
    "FOR EACH STATEMENT EXECUTE FUNCTION community_moderation_actions_are_append_only()",
)
for _ddl in (APPEND_ONLY_FUNCTION, *APPEND_ONLY_TRIGGERS):
    event.listen(CommunityModerationAction.__table__, "after_create", DDL(_ddl))  # type: ignore[no-untyped-call]
