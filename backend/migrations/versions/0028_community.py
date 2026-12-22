"""Community: communities, members, posts, replies, reports, decisions and promotions (Community-Backend 4).

1. Creates the ``community_*`` tables with their CHECKs and partial unique indexes: one community per destination, one
   owner, one pending invitation or join request per person, one open report per reporter and item.
2. ``community_moderation_actions`` is append-only: the database refuses UPDATE, DELETE and TRUNCATE.
3. Lets the existing staff queue and appeal flow carry community work: two task types and ``appeals.community_action_id``.
4. Adds ``COMMUNITY_REPORT`` to ``source_type`` for advisories that come from a verified field report (D-08).

Row-level security is enabled and the browser roles get no grants, like every table. Downgrade drops everything the
Community stored, its staff tasks and its appeals; advisories marked ``COMMUNITY_REPORT`` become ``OTHER``.

Revision ID: 0028_community
Revises: 0027_settlement_void_answers
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028_community"
down_revision: str | None = "0027_settlement_void_answers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "communities",
    "community_invitations",
    "community_join_requests",
    "community_memberships",
    "community_posts",
    "community_media",
    "community_promotions",
    "community_replies",
    "community_moderation_actions",
    "community_reports",
)
TASK_TYPES = "'review_moderation', 'report', 'verification', 'appeal', 'enforcement', 'tour_report', 'chat_report', 'tour_safety'"
COMMUNITY_TASKS = "'community_content', 'community_report'"
APPEAL_TARGETS = "moderation_action_id, enforcement_case_id, verification_case_id"
ACTIONS = "community_moderation_actions"
PROVENANCE_TABLES = ("destination_advisories", "destination_contacts", "destination_guide_items")  # every column of type source_type


def _lock_down(table: str) -> None:
    op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"""
        DO $$
        DECLARE r text;
        BEGIN
          FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
              EXECUTE format('REVOKE ALL ON public.{table} FROM %I', r);
            END IF;
          END LOOP;
        END $$;
        """
    )


def upgrade() -> None:
    # A new enum value cannot be used in the transaction that adds it, so it is committed on its own.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE source_type ADD VALUE IF NOT EXISTS 'COMMUNITY_REPORT'")

    op.create_table(
        "communities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=60), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=True),
        sa.Column("name_bn", sa.String(length=80), nullable=True),
        sa.Column("name_en", sa.String(length=80), nullable=True),
        sa.Column("description_bn", sa.String(length=300), nullable=True),
        sa.Column("description_en", sa.String(length=300), nullable=True),
        sa.Column("status", sa.String(length=10), server_default="ACTIVE", nullable=False),
        sa.Column("share_token_digest", sa.LargeBinary(length=32), nullable=True),
        sa.Column("share_token_key_id", sa.String(length=16), nullable=True),
        sa.Column("share_rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("(kind = 'DESTINATION' AND destination_id IS NOT NULL) OR (kind = 'TOPIC' AND destination_id IS NULL) OR kind = 'PRIVATE'", name="ck_communities_destination"),
        sa.CheckConstraint("kind = 'PRIVATE' OR share_token_digest IS NULL", name="ck_communities_share_private"),
        sa.CheckConstraint("kind IN ('DESTINATION', 'TOPIC', 'PRIVATE')", name="ck_communities_kind"),
        sa.CheckConstraint("slug ~ '^[a-z0-9][a-z0-9-]{2,59}$'", name="ck_communities_slug"),
        sa.CheckConstraint("status IN ('ACTIVE', 'ARCHIVED')", name="ck_communities_status"),
        sa.CheckConstraint("(share_token_digest IS NULL) = (share_token_key_id IS NULL)", name="ck_communities_share_key_pair"),
        sa.CheckConstraint("name_bn IS NOT NULL OR name_en IS NOT NULL", name="ck_communities_name"),
        sa.CheckConstraint("version >= 1", name="ck_communities_version"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["destination_id"], ["destinations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_communities_slug"),
    )
    op.create_index("ix_communities_open_list", "communities", ["status", "kind", "name_en"], unique=False, postgresql_where=sa.text("kind <> 'PRIVATE'"))
    op.create_index("uq_communities_destination", "communities", ["destination_id"], unique=True, postgresql_where=sa.text("kind = 'DESTINATION'"))
    op.create_table(
        "community_invitations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("invitee_user_id", sa.UUID(), nullable=False),
        sa.Column("invited_by", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=9), server_default="PENDING", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'REVOKED', 'EXPIRED')", name="ck_community_invitations_status"),
        sa.CheckConstraint("expires_at > created_at", name="ck_community_invitations_expiry"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["invited_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["invitee_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_invitations_expiry", "community_invitations", ["expires_at"], unique=False, postgresql_where=sa.text("status = 'PENDING'"))
    op.create_index("ix_community_invitations_invitee", "community_invitations", ["invitee_user_id", "status", sa.literal_column("created_at DESC")], unique=False)
    op.create_index("uq_community_invitations_pending", "community_invitations", ["community_id", "invitee_user_id"], unique=True, postgresql_where=sa.text("status = 'PENDING'"))
    op.create_table(
        "community_join_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=9), server_default="PENDING", nullable=False),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED', 'WITHDRAWN')", name="ck_community_join_requests_status"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_join_requests_queue", "community_join_requests", ["community_id", "status", "created_at"], unique=False)
    op.create_index("ix_community_join_requests_user", "community_join_requests", ["user_id", sa.literal_column("created_at DESC")], unique=False)
    op.create_index("uq_community_join_requests_pending", "community_join_requests", ["community_id", "user_id"], unique=True, postgresql_where=sa.text("status = 'PENDING'"))
    op.create_table(
        "community_memberships",
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=10), server_default="MEMBER", nullable=False),
        sa.Column("status", sa.String(length=8), server_default="ACTIVE", nullable=False),
        sa.Column("published_posts", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("role_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("muted_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint("muted_until IS NULL OR status IN ('MUTED', 'LEFT')", name="ck_community_memberships_mute"),
        sa.CheckConstraint("role IN ('OWNER', 'MODERATOR', 'MEMBER')", name="ck_community_memberships_role"),
        sa.CheckConstraint("status <> 'MUTED' OR muted_until IS NOT NULL", name="ck_community_memberships_muted_until"),
        sa.CheckConstraint("status IN ('ACTIVE', 'MUTED', 'LEFT', 'REMOVED')", name="ck_community_memberships_status"),
        sa.CheckConstraint("published_posts >= 0", name="ck_community_memberships_published"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("community_id", "user_id", name="community_memberships_pkey"),
    )
    op.create_index("ix_community_memberships_active", "community_memberships", ["community_id", "status"], unique=False)
    op.create_index("ix_community_memberships_mute_expiry", "community_memberships", ["muted_until"], unique=False, postgresql_where=sa.text("status = 'MUTED'"))
    op.create_index("ix_community_memberships_user", "community_memberships", ["user_id", "status"], unique=False)
    op.create_index("uq_community_one_owner", "community_memberships", ["community_id"], unique=True, postgresql_where=sa.text("role = 'OWNER' AND status IN ('ACTIVE', 'MUTED')"))
    op.create_table(
        "community_posts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("author_user_id", sa.UUID(), nullable=True),
        sa.Column("client_id", sa.UUID(), nullable=False),
        sa.Column("client_digest", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("report_subject", sa.String(length=8), nullable=True),
        sa.Column("observed_on", sa.Date(), nullable=True),
        sa.Column("title", sa.String(length=480), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=5), nullable=False),
        sa.Column("status", sa.String(length=9), server_default="PENDING", nullable=False),
        sa.Column("hidden_by_report", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("accepted_reply_id", sa.UUID(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tombstoned_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(kind = 'FIELD_REPORT') = (report_subject IS NOT NULL) AND (kind = 'FIELD_REPORT') = (observed_on IS NOT NULL)", name="ck_community_posts_field_report"),
        sa.CheckConstraint("kind = 'QUESTION' OR accepted_reply_id IS NULL", name="ck_community_posts_accepted"),
        sa.CheckConstraint("kind IN ('QUESTION', 'TIP', 'FIELD_REPORT')", name="ck_community_posts_kind"),
        sa.CheckConstraint("language IN ('BN', 'EN', 'MIXED')", name="ck_community_posts_language"),
        sa.CheckConstraint("report_subject IN ('ROAD', 'WEATHER', 'CROWD', 'PRICE', 'CLOSURE', 'SAFETY')", name="ck_community_posts_subject"),
        sa.CheckConstraint("status <> 'PUBLISHED' OR published_at IS NOT NULL", name="ck_community_posts_published_at"),
        sa.CheckConstraint("status IN ('PENDING', 'PUBLISHED', 'HIDDEN', 'REJECTED', 'WITHDRAWN', 'DELETED')", name="ck_community_posts_status"),
        sa.CheckConstraint("body IS NOT NULL OR tombstoned_at IS NOT NULL", name="ck_community_posts_body"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("author_user_id", "client_id", name="uq_community_posts_client"),
    )
    op.create_index("ix_community_posts_author", "community_posts", ["author_user_id", "community_id", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")], unique=False)
    op.create_index("ix_community_posts_feed", "community_posts", ["community_id", "status", sa.literal_column("published_at DESC"), sa.literal_column("id DESC")], unique=False)
    op.create_index("ix_community_posts_feed_kind", "community_posts", ["community_id", "kind", sa.literal_column("published_at DESC"), sa.literal_column("id DESC")], unique=False, postgresql_where=sa.text("status = 'PUBLISHED'"))
    op.create_index("ix_community_posts_queue", "community_posts", ["community_id", "created_at"], unique=False, postgresql_where=sa.text("status = 'PENDING'"))
    op.create_index("ix_community_posts_retention", "community_posts", ["decided_at"], unique=False, postgresql_where=sa.text("status = 'REJECTED' AND tombstoned_at IS NULL"))
    op.create_table(
        "community_media",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("post_id", sa.UUID(), nullable=False),
        sa.Column("uploader_id", sa.UUID(), nullable=True),
        sa.Column("kind", sa.String(length=8), server_default="image", nullable=False),
        sa.Column("state", sa.String(length=16), server_default="awaiting_upload", nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("quarantine_key", sa.String(length=300), nullable=False),
        sa.Column("processed_key", sa.String(length=300), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("alt_text", sa.String(length=250), nullable=False),
        sa.Column("caption", sa.String(length=300), nullable=True),
        sa.Column("ownership_declared", sa.Boolean(), nullable=False),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("files_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind = 'image'", name="ck_community_media_kind"),
        sa.CheckConstraint("state IN ('awaiting_upload', 'pending', 'approved', 'rejected', 'removed')", name="ck_community_media_state"),
        sa.CheckConstraint("state IN ('awaiting_upload', 'removed') OR processed_key IS NOT NULL", name="ck_community_media_processed"),
        sa.CheckConstraint("ownership_declared", name="ck_community_media_ownership"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("processed_key"),
        sa.UniqueConstraint("quarantine_key"),
    )
    op.create_index("ix_community_media_cleanup", "community_media", ["created_at"], unique=False, postgresql_where=sa.text("state IN ('awaiting_upload', 'removed') AND files_deleted_at IS NULL"))
    op.create_index("ix_community_media_post", "community_media", ["post_id", "position"], unique=False)
    op.create_table(
        "community_promotions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("post_id", sa.UUID(), nullable=False),
        sa.Column("promoted_by", sa.UUID(), nullable=False),
        sa.Column("target", sa.String(length=18), nullable=False),
        sa.Column("status", sa.String(length=8), server_default="OPEN", nullable=False),
        sa.Column("result_ref", sa.String(length=120), nullable=True),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status <> 'ACCEPTED' OR result_ref IS NOT NULL", name="ck_community_promotions_result"),
        sa.CheckConstraint("status IN ('OPEN', 'ACCEPTED', 'DECLINED')", name="ck_community_promotions_status"),
        sa.CheckConstraint("target IN ('ADVISORY_CANDIDATE', 'PRICE_CANDIDATE')", name="ck_community_promotions_target"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["promoted_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_promotions_list", "community_promotions", ["status", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")], unique=False)
    op.create_index("uq_community_promotions_open", "community_promotions", ["post_id", "target"], unique=True, postgresql_where=sa.text("status = 'OPEN'"))
    op.create_table(
        "community_replies",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("post_id", sa.UUID(), nullable=False),
        sa.Column("author_user_id", sa.UUID(), nullable=True),
        sa.Column("client_id", sa.UUID(), nullable=False),
        sa.Column("client_digest", sa.String(length=64), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=9), server_default="PUBLISHED", nullable=False),
        sa.Column("hidden_by_report", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tombstoned_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status <> 'PUBLISHED' OR published_at IS NOT NULL", name="ck_community_replies_published_at"),
        sa.CheckConstraint("status IN ('PENDING', 'PUBLISHED', 'HIDDEN', 'REJECTED', 'WITHDRAWN', 'DELETED')", name="ck_community_replies_status"),
        sa.CheckConstraint("body IS NOT NULL OR tombstoned_at IS NOT NULL", name="ck_community_replies_body"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("author_user_id", "client_id", name="uq_community_replies_client"),
    )
    op.create_index("ix_community_replies_count", "community_replies", ["post_id"], unique=False, postgresql_where=sa.text("status = 'PUBLISHED'"))
    op.create_index("ix_community_replies_thread", "community_replies", ["post_id", "status", "published_at", "id"], unique=False)
    op.create_table(
        "community_moderation_actions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("target_kind", sa.String(length=12), nullable=False),
        sa.Column("post_id", sa.UUID(), nullable=True),
        sa.Column("reply_id", sa.UUID(), nullable=True),
        sa.Column("member_user_id", sa.UUID(), nullable=True),
        sa.Column("join_request_id", sa.UUID(), nullable=True),
        sa.Column("actor_user_id", sa.UUID(), nullable=False),
        sa.Column("actor_authority", sa.String(length=14), nullable=False),
        sa.Column("decision", sa.String(length=13), nullable=False),
        sa.Column("previous_state", sa.String(length=12), nullable=False),
        sa.Column("new_state", sa.String(length=12), nullable=False),
        sa.Column("reason_code", sa.String(length=60), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("report_id", sa.UUID(), nullable=True),
        sa.Column("task_id", sa.UUID(), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("(post_id IS NOT NULL) = (target_kind = 'POST') AND (reply_id IS NOT NULL) = (target_kind = 'REPLY') AND (member_user_id IS NOT NULL) = (target_kind = 'MEMBERSHIP') AND (join_request_id IS NOT NULL) = (target_kind = 'JOIN_REQUEST')", name="ck_cma_target"),
        sa.CheckConstraint("actor_authority IN ('COMMUNITY_ROLE', 'PLATFORM_ROLE')", name="ck_cma_authority"),
        sa.CheckConstraint("decision IN ('PUBLISH', 'REJECT', 'HIDE', 'RESTORE', 'DELETE', 'MUTE', 'UNMUTE', 'REMOVE_MEMBER', 'APPROVE_JOIN', 'REJECT_JOIN', 'ARCHIVE')", name="ck_cma_decision"),
        sa.CheckConstraint("target_kind IN ('POST', 'REPLY', 'MEMBERSHIP', 'JOIN_REQUEST', 'COMMUNITY')", name="ck_cma_target_kind"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["join_request_id"], ["community_join_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["member_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reply_id"], ["community_replies.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cma_community", "community_moderation_actions", ["community_id", sa.literal_column("created_at DESC")], unique=False)
    op.create_index("ix_cma_member", "community_moderation_actions", ["member_user_id"], unique=False)
    op.create_index("ix_cma_post", "community_moderation_actions", ["post_id"], unique=False)
    op.create_index("ix_cma_reply", "community_moderation_actions", ["reply_id"], unique=False)
    op.create_table(
        "community_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("community_id", sa.UUID(), nullable=False),
        sa.Column("target_kind", sa.String(length=5), nullable=False),
        sa.Column("post_id", sa.UUID(), nullable=True),
        sa.Column("reply_id", sa.UUID(), nullable=True),
        sa.Column("reporter_user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("details", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=9), server_default="OPEN", nullable=False),
        sa.Column("community_decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.UUID(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("(target_kind = 'POST' AND post_id IS NOT NULL AND reply_id IS NULL) OR (target_kind = 'REPLY' AND reply_id IS NOT NULL AND post_id IS NULL)", name="ck_community_reports_target"),
        sa.CheckConstraint("reason IN ('spam', 'harassment', 'false_information', 'privacy', 'impersonation', 'safety_misinformation', 'copyright', 'conflict_of_interest', 'other')", name="ck_community_reports_reason"),
        sa.CheckConstraint("status IN ('OPEN', 'ACTIONED', 'DISMISSED')", name="ck_community_reports_status"),
        sa.ForeignKeyConstraint(["community_id"], ["communities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reply_id"], ["community_replies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reporter_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_reports_post", "community_reports", ["post_id"], unique=False, postgresql_where=sa.text("status = 'OPEN'"))
    op.create_index("ix_community_reports_queue", "community_reports", ["community_id", "status", "created_at"], unique=False)
    op.create_index("ix_community_reports_reply", "community_reports", ["reply_id"], unique=False, postgresql_where=sa.text("status = 'OPEN'"))
    op.create_index("uq_community_reports_open_post", "community_reports", ["reporter_user_id", "post_id"], unique=True, postgresql_where=sa.text("status = 'OPEN' AND post_id IS NOT NULL"))
    op.create_index("uq_community_reports_open_reply", "community_reports", ["reporter_user_id", "reply_id"], unique=True, postgresql_where=sa.text("status = 'OPEN' AND reply_id IS NOT NULL"))

    # posts and replies point at each other, so this one is added last; deferred, because both rows can change together
    op.create_foreign_key(
        "fk_community_posts_accepted_reply", "community_posts", "community_replies", ["accepted_reply_id"], ["id"],
        ondelete="SET NULL", deferrable=True, initially="DEFERRED",
    )

    op.execute(
        "CREATE OR REPLACE FUNCTION community_moderation_actions_are_append_only() RETURNS trigger SET search_path = '' AS $$ "
        "BEGIN RAISE EXCEPTION 'community_moderation_actions is append-only'; END; $$ LANGUAGE plpgsql"
    )
    op.execute(
        f"CREATE TRIGGER {ACTIONS}_no_change BEFORE UPDATE OR DELETE ON {ACTIONS} "
        "FOR EACH ROW EXECUTE FUNCTION community_moderation_actions_are_append_only()"
    )
    op.execute(
        f"CREATE TRIGGER {ACTIONS}_no_truncate BEFORE TRUNCATE ON {ACTIONS} "
        "FOR EACH STATEMENT EXECUTE FUNCTION community_moderation_actions_are_append_only()"
    )

    op.drop_constraint("ck_moderation_tasks_type", "moderation_tasks", type_="check")
    op.create_check_constraint("ck_moderation_tasks_type", "moderation_tasks", f"task_type IN ({TASK_TYPES}, {COMMUNITY_TASKS})")

    op.add_column("appeals", sa.Column("community_action_id", sa.UUID(), nullable=True))
    op.create_foreign_key("appeals_community_action_id_fkey", "appeals", ACTIONS, ["community_action_id"], ["id"], ondelete="RESTRICT")
    op.create_index(
        "uq_appeals_community", "appeals", ["community_action_id"], unique=True,
        postgresql_where=sa.text("community_action_id IS NOT NULL AND state <> 'withdrawn'"),
    )
    op.drop_constraint("ck_appeals_one_target", "appeals", type_="check")
    op.create_check_constraint("ck_appeals_one_target", "appeals", f"num_nonnulls({APPEAL_TARGETS}, community_action_id) = 1")

    for table in TABLES:
        _lock_down(table)


def downgrade() -> None:
    op.execute("DELETE FROM moderation_tasks WHERE task_type = 'appeal' AND subject_id IN (SELECT id FROM appeals WHERE community_action_id IS NOT NULL)")
    op.execute(f"DELETE FROM moderation_tasks WHERE task_type IN ({COMMUNITY_TASKS})")
    op.execute("DELETE FROM appeals WHERE community_action_id IS NOT NULL")
    op.drop_constraint("ck_appeals_one_target", "appeals", type_="check")
    op.drop_index("uq_appeals_community", table_name="appeals")
    op.drop_constraint("appeals_community_action_id_fkey", "appeals", type_="foreignkey")
    op.drop_column("appeals", "community_action_id")
    op.create_check_constraint("ck_appeals_one_target", "appeals", f"num_nonnulls({APPEAL_TARGETS}) = 1")
    op.drop_constraint("ck_moderation_tasks_type", "moderation_tasks", type_="check")
    op.create_check_constraint("ck_moderation_tasks_type", "moderation_tasks", f"task_type IN ({TASK_TYPES})")

    op.drop_constraint("fk_community_posts_accepted_reply", "community_posts", type_="foreignkey")
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute("DROP FUNCTION IF EXISTS community_moderation_actions_are_append_only()")

    # PostgreSQL cannot drop one enum value, so the type is rebuilt without it.
    op.execute("ALTER TYPE source_type RENAME TO source_type_old")
    op.execute("CREATE TYPE source_type AS ENUM ('OFFICIAL', 'TEAM_RESEARCH', 'OPEN_LICENCE', 'VENDOR_LICENSED', 'OTHER')")
    for table in PROVENANCE_TABLES:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN source_type TYPE source_type "
            "USING (CASE WHEN source_type::text = 'COMMUNITY_REPORT' THEN 'OTHER' ELSE source_type::text END)::source_type"
        )
    op.execute("DROP TYPE source_type_old")
