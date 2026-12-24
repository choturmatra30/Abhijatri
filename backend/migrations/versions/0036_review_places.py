"""An optional place on a review, and an optional photo or video on a report (#268).

Both columns are nullable: every existing review stays a review of the whole destination, and a report without
``media_id`` is about the review itself, as before. A place or a photo that is deleted later clears the link and
never the review or the report.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0036_review_places"
down_revision: str | None = "0035_destination_places"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reviews", sa.Column("place_id", sa.UUID(), nullable=True))
    op.create_foreign_key("fk_reviews_place", "reviews", "destination_places", ["place_id"], ["id"], ondelete="SET NULL")
    op.create_index(
        "ix_reviews_published_place",
        "reviews",
        ["place_id", sa.text("published_at DESC"), sa.text("id DESC")],
        postgresql_where=sa.text("status = 'PUBLISHED' AND place_id IS NOT NULL"),
    )
    op.add_column("reports", sa.Column("media_id", sa.UUID(), nullable=True))
    op.create_foreign_key("fk_reports_media", "reports", "review_media", ["media_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_reports_media", "reports", type_="foreignkey")
    op.drop_column("reports", "media_id")
    op.drop_index("ix_reviews_published_place", table_name="reviews", postgresql_where=sa.text("status = 'PUBLISHED' AND place_id IS NOT NULL"))
    op.drop_constraint("fk_reviews_place", "reviews", type_="foreignkey")
    op.drop_column("reviews", "place_id")
