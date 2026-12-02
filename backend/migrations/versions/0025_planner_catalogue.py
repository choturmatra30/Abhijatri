"""E06/E09/E10 cost planner: catalogue items, price records, season calendar and saved trip briefs.

- ``planner_items``: what a trip can cost at a destination, how it is selected (required, one of a choice
  group, optional) and its bilingual name.
- ``planner_price_records``: one price per item and comfort tier with low/expected/high, unit, capacity,
  basis, source, dates and licence. CHECK constraints enforce Features/Cost-Planner.md section 4.
- ``planner_season_dates``: peak and public-holiday dates per destination, or nationwide (NULL).
- ``trip_briefs``: a member's saved estimate snapshot with notes and sealed contacts.

Row-level security is enabled and the Supabase browser roles get no grants, like every table.
Downgrade drops the four tables (saved briefs and catalogue data are lost; reseed with
``scripts/seed_planner.py``).

Revision ID: 0025_planner_catalogue
Revises: 0024_tours_core
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0025_planner_catalogue"
down_revision: str | None = "0024_tours_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("planner_items", "planner_price_records", "planner_season_dates", "trip_briefs")

CATEGORIES = ("intercity_transport", "accommodation", "food", "local_transport", "entry_fee", "guide_permit", "activity", "other")
UNITS = ("per_person", "per_entry", "per_room", "per_vehicle", "per_group", "per_meal", "per_day_night", "per_trip")


def _in(column: str, values: Sequence[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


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


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.create_table(
        "planner_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_key", sa.String(64), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("selection", sa.String(16), nullable=False),
        sa.Column("choice_group", sa.String(32)),
        sa.Column("name_bn", sa.String(160), nullable=False),
        sa.Column("name_en", sa.String(160), nullable=False),
        sa.Column("description_bn", sa.Text()),
        sa.Column("description_en", sa.Text()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        *_timestamps(),
        sa.UniqueConstraint("destination_id", "item_key", name="uq_planner_items_destination_key"),
        sa.CheckConstraint(_in("category", CATEGORIES), name="ck_planner_items_category"),
        sa.CheckConstraint("selection IN ('required', 'choice', 'optional')", name="ck_planner_items_selection"),
        sa.CheckConstraint("(selection = 'choice') = (choice_group IS NOT NULL)", name="ck_planner_items_choice_group_iff_choice"),
        sa.CheckConstraint(
            "choice_group IS NULL OR choice_group IN ('intercity_transport', 'accommodation', 'local_transport')",
            name="ck_planner_items_choice_group",
        ),
        sa.CheckConstraint("item_key ~ '^[a-z0-9][a-z0-9_-]{1,63}$'", name="ck_planner_items_key_format"),
    )
    op.create_index("ix_planner_items_destination_id", "planner_items", ["destination_id"])

    op.create_table(
        "planner_price_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("planner_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tier", sa.String(16), nullable=False),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("capacity", sa.Integer()),
        sa.Column("basis", sa.String(8)),
        sa.Column("low", sa.Integer(), nullable=False),
        sa.Column("expected", sa.Integer(), nullable=False),
        sa.Column("high", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(24), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text()),
        sa.Column("publisher", sa.String(160), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date()),
        sa.Column("reports", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("licence", sa.String(160), nullable=False),
        sa.Column("researcher", sa.String(120), nullable=False),
        sa.Column("reviewer", sa.String(120)),
        sa.Column("notes", sa.Text()),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        *_timestamps(),
        sa.CheckConstraint("tier IN ('economy', 'standard', 'premium')", name="ck_planner_records_tier"),
        sa.CheckConstraint(_in("unit", UNITS), name="ck_planner_records_unit"),
        sa.CheckConstraint(
            "source_type IN ('official', 'verified_operator', 'community_report')", name="ck_planner_records_source_type"
        ),
        sa.CheckConstraint("status IN ('draft', 'published', 'retired')", name="ck_planner_records_status"),
        sa.CheckConstraint("low >= 0 AND low <= expected AND expected <= high", name="ck_planner_records_amount_order"),
        sa.CheckConstraint(
            "(unit IN ('per_group', 'per_room', 'per_vehicle')) = (capacity IS NOT NULL)",
            name="ck_planner_records_capacity_by_unit",
        ),
        sa.CheckConstraint("capacity IS NULL OR capacity >= 1", name="ck_planner_records_capacity_positive"),
        sa.CheckConstraint(
            "(unit IN ('per_day_night', 'per_group')) = (basis IS NOT NULL)", name="ck_planner_records_basis_by_unit"
        ),
        sa.CheckConstraint("basis IS NULL OR basis IN ('day', 'night', 'trip')", name="ck_planner_records_basis"),
        sa.CheckConstraint("reports >= 0", name="ck_planner_records_reports"),
        sa.CheckConstraint("valid_until IS NULL OR valid_until >= verified_on", name="ck_planner_records_validity"),
        sa.CheckConstraint("version >= 1", name="ck_planner_records_version"),
    )
    op.create_index("ix_planner_records_item_tier_status", "planner_price_records", ["item_id", "tier", "status"])

    op.create_table(
        "planner_season_dates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("destinations.id", ondelete="CASCADE")),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("band", sa.String(16), nullable=False),
        sa.Column("label_bn", sa.String(160), nullable=False),
        sa.Column("label_en", sa.String(160), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("band IN ('peak', 'public_holiday')", name="ck_planner_season_band"),
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_planner_season_dates ON planner_season_dates "
        "(coalesce(destination_id, '00000000-0000-0000-0000-000000000000'::uuid), day, band)"
    )
    op.create_index("ix_planner_season_dates_day", "planner_season_dates", ["day"])

    op.create_table(
        "trip_briefs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("inputs", postgresql.JSONB(), nullable=False),
        sa.Column("estimate", postgresql.JSONB(), nullable=False),
        sa.Column("rules_version", sa.String(40), nullable=False),
        sa.Column("catalogue_version", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("contacts_enc", sa.LargeBinary()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        *_timestamps(),
        sa.CheckConstraint("char_length(title) BETWEEN 1 AND 120", name="ck_trip_briefs_title"),
        sa.CheckConstraint("notes IS NULL OR char_length(notes) <= 2000", name="ck_trip_briefs_notes"),
        sa.CheckConstraint("version >= 1", name="ck_trip_briefs_version"),
    )
    op.create_index("ix_trip_briefs_owner_updated", "trip_briefs", ["owner_user_id", "updated_at", "id"])

    for table in TABLES:
        _lock_down(table)


def downgrade() -> None:
    op.drop_index("ix_trip_briefs_owner_updated", table_name="trip_briefs")
    op.drop_table("trip_briefs")
    op.drop_index("ix_planner_season_dates_day", table_name="planner_season_dates")
    op.execute("DROP INDEX IF EXISTS uq_planner_season_dates")
    op.drop_table("planner_season_dates")
    op.drop_index("ix_planner_records_item_tier_status", table_name="planner_price_records")
    op.drop_table("planner_price_records")
    op.drop_index("ix_planner_items_destination_id", table_name="planner_items")
    op.drop_table("planner_items")
