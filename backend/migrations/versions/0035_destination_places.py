"""Places inside a destination, their stays, food and activities, and "Report wrong info" (#266).

``destination_places`` and ``place_listings`` hold sourced, dated records; the composite foreign key keeps a
listing in the destination of its place. ``place_info_reports`` feeds the moderation queue through the new task
type ``place_report``. Nothing existing changes: guide items stay as they are.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0035_destination_places"
down_revision: str | None = "0034_planner_fixed_length"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("destination_places", "place_listings", "place_info_reports")
# The type exists since the first destination tables; this migration only uses it.
SOURCE_TYPE = postgresql.ENUM(
    "OFFICIAL", "TEAM_RESEARCH", "OPEN_LICENCE", "VENDOR_LICENSED", "OTHER", "COMMUNITY_REPORT", name="source_type", create_type=False
)
TASK_TYPES = (
    "review_moderation",
    "report",
    "verification",
    "appeal",
    "enforcement",
    "tour_report",
    "chat_report",
    "tour_safety",
    "community_content",
    "community_report",
)


def _task_types(*values: str) -> None:
    op.drop_constraint("ck_moderation_tasks_type", "moderation_tasks", type_="check")
    op.create_check_constraint("ck_moderation_tasks_type", "moderation_tasks", "task_type IN (" + ", ".join(f"'{v}'" for v in values) + ")")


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
    op.create_table(
        "destination_places",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("place_type", sa.String(length=16), nullable=False),
        sa.Column("name_bn", sa.String(length=160), nullable=False),
        sa.Column("name_en", sa.String(length=160), nullable=False),
        sa.Column("summary_bn", sa.Text(), nullable=False),
        sa.Column("summary_en", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("fee_min_bdt", sa.Integer(), nullable=True),
        sa.Column("fee_max_bdt", sa.Integer(), nullable=True),
        sa.Column("fee_note_bn", sa.String(length=300), nullable=True),
        sa.Column("fee_note_en", sa.String(length=300), nullable=True),
        sa.Column("hours_bn", sa.String(length=200), nullable=True),
        sa.Column("hours_en", sa.String(length=200), nullable=True),
        sa.Column("visit_info_verified_on", sa.Date(), nullable=True),
        sa.Column("visit_info_source_ref", sa.Text(), nullable=True),
        sa.Column("visit_info_is_estimate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("photo_src", sa.String(length=300), nullable=True),
        sa.Column("photo_credit", sa.String(length=200), nullable=True),
        sa.Column("photo_licence", sa.String(length=60), nullable=True),
        sa.Column("photo_source_url", sa.Text(), nullable=True),
        sa.Column("photo_alt_bn", sa.String(length=250), nullable=True),
        sa.Column("photo_alt_en", sa.String(length=250), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", SOURCE_TYPE, nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("publisher", sa.String(length=160), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("next_review_on", sa.Date(), nullable=True),
        sa.Column("licence", sa.String(length=160), nullable=False),
        sa.Column("researcher", sa.String(length=120), nullable=False),
        sa.Column("reviewer", sa.String(length=120), nullable=True),
        sa.CheckConstraint(
            "place_type IN ('beach', 'nature', 'waterfall', 'river', 'park', 'heritage', 'religious', 'viewpoint', 'museum', 'town')",
            name="ck_places_type",
        ),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_places_slug"),
        sa.CheckConstraint(
            "(fee_min_bdt IS NULL AND hours_bn IS NULL AND fee_note_bn IS NULL) OR (visit_info_verified_on IS NOT NULL AND visit_info_source_ref IS NOT NULL)",
            name="ck_places_visit_info_sourced",
        ),
        sa.CheckConstraint(
            "(fee_min_bdt IS NULL) = (fee_max_bdt IS NULL) AND (fee_min_bdt IS NULL OR (fee_min_bdt >= 0 AND fee_max_bdt >= fee_min_bdt))",
            name="ck_places_fee_range",
        ),
        sa.CheckConstraint("(fee_note_bn IS NULL) = (fee_note_en IS NULL)", name="ck_places_fee_note_pair"),
        sa.CheckConstraint("(hours_bn IS NULL) = (hours_en IS NULL)", name="ck_places_hours_pair"),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="ck_places_coordinates"),
        sa.CheckConstraint(
            "num_nonnulls(photo_src, photo_credit, photo_licence, photo_source_url, photo_alt_bn, photo_alt_en) IN (0, 6)",
            name="ck_places_photo_credited",
        ),
        sa.ForeignKeyConstraint(["destination_id"], ["destinations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("destination_id", "slug", name="uq_places_destination_slug"),
        sa.UniqueConstraint("id", "destination_id", name="uq_places_id_destination"),
    )
    op.create_index("ix_places_destination_order", "destination_places", ["destination_id", "sort_order"], unique=False)
    op.create_table(
        "place_listings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("place_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("name_bn", sa.String(length=160), nullable=False),
        sa.Column("name_en", sa.String(length=160), nullable=False),
        sa.Column("summary_bn", sa.Text(), nullable=False),
        sa.Column("summary_en", sa.Text(), nullable=False),
        sa.Column("price_band", sa.String(length=8), nullable=True),
        sa.Column("price_min_bdt", sa.Integer(), nullable=True),
        sa.Column("price_max_bdt", sa.Integer(), nullable=True),
        sa.Column("price_unit", sa.String(length=16), nullable=True),
        sa.Column("price_verified_on", sa.Date(), nullable=True),
        sa.Column("price_source_ref", sa.Text(), nullable=True),
        sa.Column("price_is_estimate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("facilities", postgresql.ARRAY(sa.String(length=40)), server_default=sa.text("'{}'::varchar[]"), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("website", sa.String(length=300), nullable=True),
        sa.Column("address_bn", sa.String(length=300), nullable=True),
        sa.Column("address_en", sa.String(length=300), nullable=True),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("distance_km", sa.Numeric(precision=6, scale=1), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", SOURCE_TYPE, nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("publisher", sa.String(length=160), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("next_review_on", sa.Date(), nullable=True),
        sa.Column("licence", sa.String(length=160), nullable=False),
        sa.Column("researcher", sa.String(length=120), nullable=False),
        sa.Column("reviewer", sa.String(length=120), nullable=True),
        sa.CheckConstraint("kind <> 'stay' OR price_band IS NOT NULL", name="ck_listings_stay_has_band"),
        sa.CheckConstraint("kind IN ('stay', 'eat', 'do')", name="ck_listings_kind"),
        sa.CheckConstraint("phone IS NULL OR phone ~ '^\\+?[0-9][0-9 -]{2,30}$'", name="ck_listings_phone"),
        sa.CheckConstraint("price_band IS NULL OR price_band IN ('budget', 'mid', 'premium')", name="ck_listings_price_band"),
        sa.CheckConstraint(
            "price_unit IS NULL OR price_unit IN ('room_night', 'person_meal', 'person', 'boat_trip', 'vehicle_trip', 'group')",
            name="ck_listings_price_unit",
        ),
        sa.CheckConstraint("website IS NULL OR website ~ '^https?://'", name="ck_listings_website"),
        sa.CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_listings_coordinates_pair"),
        sa.CheckConstraint("distance_km IS NULL OR distance_km >= 0", name="ck_listings_distance"),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)", name="ck_listings_coordinates"
        ),
        sa.CheckConstraint(
            "num_nonnulls(price_min_bdt, price_max_bdt, price_unit, price_verified_on, price_source_ref) IN (0, 5)",
            name="ck_listings_price_sourced",
        ),
        sa.CheckConstraint(
            "price_min_bdt IS NULL OR (price_min_bdt >= 0 AND price_max_bdt >= price_min_bdt)", name="ck_listings_price_range"
        ),
        sa.ForeignKeyConstraint(["destination_id"], ["destinations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["place_id", "destination_id"],
            ["destination_places.id", "destination_places.destination_id"],
            name="fk_listings_place_same_destination",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_listings_destination", "place_listings", ["destination_id"], unique=False)
    op.create_index("ix_listings_place_kind", "place_listings", ["place_id", "kind", "sort_order"], unique=False)
    op.create_table(
        "place_info_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("place_id", sa.UUID(), nullable=True),
        sa.Column("listing_id", sa.UUID(), nullable=True),
        sa.Column("reporter_user_id", sa.UUID(), nullable=True),
        sa.Column("reporter_scope_hash", sa.LargeBinary(length=32), nullable=True),
        sa.Column("reason_code", sa.String(length=20), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("state", sa.String(length=16), server_default="open", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("resolved_by", sa.UUID(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "reason_code IN ('closed', 'wrong_price', 'wrong_contact', 'wrong_location', 'other')", name="ck_place_reports_reason"
        ),
        sa.CheckConstraint("state IN ('open', 'being_checked', 'resolved', 'dismissed')", name="ck_place_reports_state"),
        sa.CheckConstraint("(reporter_user_id IS NULL) <> (reporter_scope_hash IS NULL)", name="ck_place_reports_source"),
        sa.CheckConstraint("num_nonnulls(place_id, listing_id) = 1", name="ck_place_reports_one_target"),
        sa.ForeignKeyConstraint(["listing_id"], ["place_listings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["place_id"], ["destination_places.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reporter_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_place_reports_listing", "place_info_reports", ["listing_id"], unique=False)
    op.create_index("ix_place_reports_place", "place_info_reports", ["place_id"], unique=False)
    op.create_index(
        "uq_place_reports_open_member",
        "place_info_reports",
        ["reporter_user_id", sa.literal_column("coalesce(place_id, listing_id)")],
        unique=True,
        postgresql_where=sa.text("reporter_user_id IS NOT NULL AND state IN ('open', 'being_checked')"),
    )
    op.create_index(
        "uq_place_reports_open_scope",
        "place_info_reports",
        ["reporter_scope_hash", sa.literal_column("coalesce(place_id, listing_id)")],
        unique=True,
        postgresql_where=sa.text("reporter_scope_hash IS NOT NULL AND state IN ('open', 'being_checked')"),
    )
    for table in TABLES:
        _lock_down(table)
    _task_types(*TASK_TYPES, "place_report")


def downgrade() -> None:
    op.execute("DELETE FROM moderation_tasks WHERE task_type = 'place_report'")
    _task_types(*TASK_TYPES)
    op.drop_index(
        "uq_place_reports_open_scope",
        table_name="place_info_reports",
        postgresql_where=sa.text("reporter_scope_hash IS NOT NULL AND state IN ('open', 'being_checked')"),
    )
    op.drop_index(
        "uq_place_reports_open_member",
        table_name="place_info_reports",
        postgresql_where=sa.text("reporter_user_id IS NOT NULL AND state IN ('open', 'being_checked')"),
    )
    op.drop_index("ix_place_reports_place", table_name="place_info_reports")
    op.drop_index("ix_place_reports_listing", table_name="place_info_reports")
    op.drop_table("place_info_reports")
    op.drop_index("ix_listings_place_kind", table_name="place_listings")
    op.drop_index("ix_listings_destination", table_name="place_listings")
    op.drop_table("place_listings")
    op.drop_index("ix_places_destination_order", table_name="destination_places")
    op.drop_table("destination_places")
