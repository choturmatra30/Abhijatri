"""Account deletion (Decisions CD-5, Community-Backend 7.12).

1. ``users.status`` may be ``deleted``: the emptied row stays, so nothing that belongs to other people is lost.
2. ``reviews.author_deleted_at``: a review without an author used to mean a Guest review. Now there is a third case,
   a member whose account is gone. ``review_media.uploader_id`` may be empty for the same reason.
3. ``account_deletions``: the deletion record, and what is still left to remove from Auth and Storage.

Downgrade refuses while an account has been deleted: the older version cannot describe such a review, and the choice
between losing it and calling it a Guest review is not one a migration should make.

Revision ID: 0029_account_deletion
Revises: 0028_community
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0029_account_deletion"
down_revision: str | None = "0028_community"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MEMBER = "(author_user_id IS NOT NULL AND author_deleted_at IS NULL AND guest_display_name IS NULL AND guest_scope_hash IS NULL)"
GUEST = "(author_user_id IS NULL AND author_deleted_at IS NULL AND guest_display_name IS NOT NULL AND guest_scope_hash IS NOT NULL)"
DELETED = "(author_user_id IS NULL AND author_deleted_at IS NOT NULL AND guest_display_name IS NULL AND guest_scope_hash IS NULL)"
OLD_SHAPE = (
    "(author_user_id IS NOT NULL AND guest_display_name IS NULL AND guest_scope_hash IS NULL) OR "
    "(author_user_id IS NULL AND guest_display_name IS NOT NULL AND guest_scope_hash IS NOT NULL)"
)
TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.drop_constraint("ck_users_status", "users", type_="check")
    op.create_check_constraint("ck_users_status", "users", "status IN ('active', 'disabled', 'deleted')")

    op.add_column("reviews", sa.Column("author_deleted_at", TIME, nullable=True))
    op.drop_constraint("ck_review_author_shape", "reviews", type_="check")
    op.create_check_constraint("ck_review_author_shape", "reviews", f"{MEMBER} OR {GUEST} OR {DELETED}")
    op.alter_column("review_media", "uploader_id", existing_type=sa.UUID(), nullable=True)

    op.create_table(
        "account_deletions",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("deleted_at", TIME, nullable=False),
        sa.Column("files", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("auth_deleted_at", TIME, nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", TIME, nullable=False),
        sa.Column("last_error", sa.String(length=120), nullable=True),
        sa.Column("completed_at", TIME, nullable=True),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index("ix_account_deletions_unfinished", "account_deletions", ["next_attempt_at"], postgresql_where=sa.text("completed_at IS NULL"))
    op.execute("ALTER TABLE public.account_deletions ENABLE ROW LEVEL SECURITY")
    op.execute(
        """
        DO $$
        DECLARE r text;
        BEGIN
          FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
              EXECUTE format('REVOKE ALL ON public.account_deletions FROM %I', r);
            END IF;
          END LOOP;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM account_deletions) OR EXISTS (SELECT 1 FROM users WHERE status = 'deleted') THEN
            RAISE EXCEPTION 'accounts have been deleted: 0029_account_deletion cannot be undone';
          END IF;
        END $$;
        """
    )
    op.drop_table("account_deletions")
    op.alter_column("review_media", "uploader_id", existing_type=sa.UUID(), nullable=False)
    op.drop_constraint("ck_review_author_shape", "reviews", type_="check")
    op.drop_column("reviews", "author_deleted_at")
    op.create_check_constraint("ck_review_author_shape", "reviews", OLD_SHAPE)
    op.drop_constraint("ck_users_status", "users", type_="check")
    op.create_check_constraint("ck_users_status", "users", "status IN ('active', 'disabled')")
