"""Cost Splitter ledgers (Features/Cost-Splitter-System-Design.md sections 11 and 11.9).

An independent ``ledgers`` module replaces the tour Budget tables of ``0024_tours_core`` (CS-01, AM-7):

1. Creates the ``ledger_*`` tables with their CHECKs, partial unique indexes, the deferred triggers that
   make payers and shares add up to each expense, append-only triggers on revisions, settlement events and
   the event feed, and the account-deletion trigger that turns a member into "Former participant" (B6).
2. Moves the tour budget (11.9 steps 2 to 7): one ``TOUR`` ledger per confirmed tour, participants from
   the tour's members, expenses with payers, shares and history, and settlements as ``CONFIRMED`` (they
   were already counted; receiver confirmation applies to new settlements).
3. Checks, per tour, that every member's balance is the same before and after; the migration aborts
   otherwise.
4. Makes the old ``expenses``, ``expense_shares``, ``expense_history`` and ``settlements`` tables read-only
   (step 8). They are dropped one release later.

Row-level security is enabled and the browser roles get no grants, like every table. Downgrade drops the
ledger tables and lifts the read-only guard; anything recorded after the upgrade is lost.

Revision ID: 0026_ledgers
Revises: 0025_planner_catalogue
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.ledgers.models import (
    AMOUNTS_ADD_UP,
    AMOUNTS_TRIGGERS,
    APPEND_ONLY,
    APPEND_ONLY_TABLES,
    FORMER_PARTICIPANT,
    append_only_trigger,
)

revision: str = "0026_ledgers"
down_revision: str | None = "0025_planner_catalogue"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = tuple(
    [
        "ledger_feedback_candidates",
        "ledgers",
        "ledger_events",
        "ledger_participants",
        "ledger_expenses",
        "ledger_invitations",
        "ledger_settlements",
        "ledger_corrections",
        "ledger_expense_payers",
        "ledger_expense_revisions",
        "ledger_expense_shares",
        "ledger_settlement_events",
        "ledger_correction_approvals",
    ]
)
LEGACY = ("expenses", "expense_shares", "expense_history", "settlements")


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


def _create_tables() -> None:
    op.create_table(
        "ledger_feedback_candidates",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("days", sa.SmallInteger(), nullable=True),
        sa.Column("party_size", sa.SmallInteger(), nullable=False),
        sa.Column("category_totals_bdt", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=10), server_default="NEW", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('NEW', 'USED', 'DISMISSED')", name="ck_ledger_feedback_status"
        ),
        sa.CheckConstraint("days IS NULL OR days BETWEEN 1 AND 60", name="ck_ledger_feedback_days"),
        sa.CheckConstraint("party_size BETWEEN 1 AND 30", name="ck_ledger_feedback_party"),
        sa.ForeignKeyConstraint(["destination_id"], ["destinations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ledgers",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("tour_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default="BDT", nullable=False),
        sa.Column("state", sa.String(length=8), server_default="OPEN", nullable=False),
        sa.Column("owner_participant_id", sa.UUID(), nullable=True),
        sa.Column("seq", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("budget_basis", sa.String(length=20), nullable=True),
        sa.Column("budget_min_paisa", sa.BigInteger(), nullable=True),
        sa.Column("budget_max_paisa", sa.BigInteger(), nullable=True),
        sa.Column("budget_party_size", sa.SmallInteger(), nullable=True),
        sa.Column("plan_source", sa.String(length=10), nullable=True),
        sa.Column("plan_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("plan_brief_id", sa.UUID(), nullable=True),
        sa.Column("plan_rules_version", sa.String(length=40), nullable=True),
        sa.Column("plan_catalogue_version", sa.String(length=64), nullable=True),
        sa.Column("plan_linked_by", sa.UUID(), nullable=True),
        sa.Column("plan_linked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by", sa.UUID(), nullable=True),
        sa.Column("feedback_offered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("(kind = 'TOUR') = (tour_id IS NOT NULL)", name="ck_ledgers_tour"),
        sa.CheckConstraint(
            "budget_basis IS NULL OR budget_basis IN ('PER_PERSON_PER_DAY', 'PER_PERSON_PER_TRIP', 'GROUP_PER_TRIP')",
            name="ck_ledgers_budget_basis",
        ),
        sa.CheckConstraint("currency = 'BDT'", name="ck_ledgers_currency"),
        sa.CheckConstraint("kind IN ('STANDALONE', 'TOUR')", name="ck_ledgers_kind"),
        sa.CheckConstraint(
            "plan_source IS NULL OR plan_source IN ('MANUAL', 'TOUR_RANGE', 'TRIP_BRIEF')",
            name="ck_ledgers_plan_source",
        ),
        sa.CheckConstraint("state IN ('OPEN', 'CLOSED', 'ARCHIVED')", name="ck_ledgers_state"),
        sa.CheckConstraint(
            "(start_date IS NULL) = (end_date IS NULL)", name="ck_ledgers_dates_pair"
        ),
        sa.CheckConstraint(
            "budget_basis IS NULL OR budget_min_paisa IS NOT NULL",
            name="ck_ledgers_budget_needs_range",
        ),
        sa.CheckConstraint(
            "budget_min_paisa IS NULL OR (budget_min_paisa > 0 AND budget_max_paisa >= budget_min_paisa)",
            name="ck_ledgers_budget_range",
        ),
        sa.CheckConstraint(
            "budget_party_size IS NULL OR budget_party_size BETWEEN 1 AND 30",
            name="ck_ledgers_budget_party",
        ),
        sa.CheckConstraint("char_length(title) BETWEEN 2 AND 80", name="ck_ledgers_title"),
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date", name="ck_ledgers_dates_order"
        ),
        sa.CheckConstraint("seq >= 0 AND version >= 1", name="ck_ledgers_counters"),
        sa.ForeignKeyConstraint(["tour_id"], ["tours.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_ledgers_tour",
        "ledgers",
        ["tour_id"],
        unique=True,
        postgresql_where=sa.text("tour_id IS NOT NULL"),
    )
    op.create_table(
        "ledger_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("actor_participant_id", sa.UUID(), nullable=True),
        sa.Column("subject_id", sa.UUID(), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("seq >= 1", name="ck_ledger_events_seq"),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ledger_id", "seq", name="uq_ledger_events_seq"),
    )
    op.create_table(
        "ledger_participants",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("role", sa.String(length=12), nullable=True),
        sa.Column("responsible_participant_id", sa.UUID(), nullable=True),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("default_weight", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("include_in_new", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_from_placeholder_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_ref", sa.String(length=64), nullable=True),
        sa.Column("feedback_consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(kind = 'COMPANION') = (responsible_participant_id IS NOT NULL)",
            name="ck_ledger_participants_companion",
        ),
        sa.CheckConstraint(
            "kind <> 'MEMBER' OR role IS NOT NULL", name="ck_ledger_participants_member_role"
        ),
        sa.CheckConstraint(
            "kind = 'MEMBER' OR user_id IS NULL", name="ck_ledger_participants_user"
        ),
        sa.CheckConstraint(
            "kind IN ('MEMBER', 'PLACEHOLDER', 'COMPANION')", name="ck_ledger_participants_kind"
        ),
        sa.CheckConstraint(
            "role IS NULL OR role IN ('OWNER', 'ORGANISER', 'PARTICIPANT')",
            name="ck_ledger_participants_role",
        ),
        sa.CheckConstraint(
            "char_length(label) BETWEEN 1 AND 60", name="ck_ledger_participants_label"
        ),
        sa.CheckConstraint("default_weight BETWEEN 1 AND 99", name="ck_ledger_participants_weight"),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["responsible_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ledger_id", "position", name="uq_ledger_participants_position"),
    )
    op.create_index("ix_ledger_participants_user", "ledger_participants", ["user_id"], unique=False)
    op.create_index(
        "uq_ledger_participants_owner",
        "ledger_participants",
        ["ledger_id"],
        unique=True,
        postgresql_where=sa.text("role = 'OWNER' AND left_at IS NULL"),
    )
    op.create_index(
        "uq_ledger_participants_user",
        "ledger_participants",
        ["ledger_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
    op.create_table(
        "ledger_expenses",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("client_id", sa.UUID(), nullable=True),
        sa.Column("author_participant_id", sa.UUID(), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("amount_paisa", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("incurred_on", sa.Date(), nullable=False),
        sa.Column("split_method", sa.String(length=8), nullable=False),
        sa.Column("rotation", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("original_amount_minor", sa.BigInteger(), nullable=True),
        sa.Column("original_currency", sa.String(length=3), nullable=True),
        sa.Column("original_exponent", sa.SmallInteger(), nullable=True),
        sa.Column("fx_rate", sa.Numeric(precision=20, scale=10), nullable=True),
        sa.Column("fx_source", sa.String(length=40), nullable=True),
        sa.Column("fx_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("receipt_object", sa.String(length=200), nullable=True),
        sa.Column("flag_state", sa.String(length=8), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by_participant_id", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('intercity_transport', 'accommodation', 'food', 'local_transport', 'entry_fee', 'guide_permit', 'activity', 'other', 'TRANSPORT', 'STAY', 'FOOD', 'ENTRY', 'OTHER')",
            name="ck_ledger_expenses_category",
        ),
        sa.CheckConstraint(
            "flag_state IS NULL OR flag_state IN ('OPEN', 'RESOLVED')",
            name="ck_ledger_expenses_flag",
        ),
        sa.CheckConstraint(
            "original_currency IS NULL OR original_currency ~ '^[A-Z]{3}$'",
            name="ck_ledger_expenses_fx_currency",
        ),
        sa.CheckConstraint(
            "split_method IN ('EQUAL', 'EXACT', 'PERCENT', 'SHARES')",
            name="ck_ledger_expenses_split_method",
        ),
        sa.CheckConstraint(
            "(original_amount_minor IS NULL) = (original_currency IS NULL) AND (original_currency IS NULL) = (original_exponent IS NULL) AND (original_currency IS NULL) = (fx_rate IS NULL) AND (original_currency IS NULL) = (fx_source IS NULL) AND (original_currency IS NULL) = (fx_at IS NULL)",
            name="ck_ledger_expenses_fx_all_or_none",
        ),
        sa.CheckConstraint(
            "amount_paisa > 0 AND amount_paisa <= 100000000", name="ck_ledger_expenses_amount"
        ),
        sa.CheckConstraint(
            "char_length(description) BETWEEN 2 AND 200", name="ck_ledger_expenses_description"
        ),
        sa.CheckConstraint("fx_rate IS NULL OR fx_rate > 0", name="ck_ledger_expenses_fx_rate"),
        sa.CheckConstraint(
            "note IS NULL OR char_length(note) <= 500", name="ck_ledger_expenses_note"
        ),
        sa.CheckConstraint("version >= 1", name="ck_ledger_expenses_version"),
        sa.ForeignKeyConstraint(
            ["author_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["deleted_by_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ledger_expenses_ledger",
        "ledger_expenses",
        ["ledger_id", "deleted_at", "incurred_on"],
        unique=False,
    )
    op.create_index(
        "uq_ledger_expenses_client",
        "ledger_expenses",
        ["ledger_id", "client_id"],
        unique=True,
        postgresql_where=sa.text("client_id IS NOT NULL"),
    )
    op.create_table(
        "ledger_invitations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("placeholder_participant_id", sa.UUID(), nullable=True),
        sa.Column("invitee_user_id", sa.UUID(), nullable=True),
        sa.Column("max_uses", sa.SmallInteger(), server_default="30", nullable=False),
        sa.Column("uses", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind = 'LINK' OR max_uses = 1", name="ck_ledger_invitations_personal_once"
        ),
        sa.CheckConstraint("kind IN ('LINK', 'PERSONAL')", name="ck_ledger_invitations_kind"),
        sa.CheckConstraint(
            "max_uses BETWEEN 1 AND 30 AND uses >= 0 AND uses <= max_uses",
            name="ck_ledger_invitations_uses",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["ledger_participants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invitee_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["placeholder_participant_id"], ["ledger_participants.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ledger_invitations_ledger", "ledger_invitations", ["ledger_id"], unique=False
    )
    op.create_index(
        "uq_ledger_invitations_token", "ledger_invitations", ["token_hash"], unique=True
    )
    op.create_table(
        "ledger_settlements",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("client_id", sa.UUID(), nullable=True),
        sa.Column("from_participant_id", sa.UUID(), nullable=False),
        sa.Column("to_participant_id", sa.UUID(), nullable=False),
        sa.Column("amount_paisa", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(length=10), server_default="PENDING", nullable=False),
        sa.Column("recorded_by_participant_id", sa.UUID(), nullable=False),
        sa.Column("confirmed_by_participant_id", sa.UUID(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_requested_by_participant_id", sa.UUID(), nullable=True),
        sa.Column("method_label", sa.String(length=8), nullable=True),
        sa.Column("note", sa.String(length=140), nullable=True),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "method_label IS NULL OR method_label IN ('BKASH', 'NAGAD', 'ROCKET', 'CASH', 'BANK', 'OTHER')",
            name="ck_ledger_settlements_method",
        ),
        sa.CheckConstraint(
            "state <> 'CONFIRMED' OR confirmed_by_participant_id IS NOT NULL",
            name="ck_ledger_settlements_confirmer",
        ),
        sa.CheckConstraint(
            "state IN ('PENDING', 'CONFIRMED', 'REJECTED', 'VOIDED')",
            name="ck_ledger_settlements_state",
        ),
        sa.CheckConstraint("amount_paisa > 0", name="ck_ledger_settlements_amount"),
        sa.CheckConstraint(
            "from_participant_id <> to_participant_id", name="ck_ledger_settlements_parties"
        ),
        sa.CheckConstraint(
            "note IS NULL OR char_length(note) <= 140", name="ck_ledger_settlements_note"
        ),
        sa.CheckConstraint("version >= 1", name="ck_ledger_settlements_version"),
        sa.ForeignKeyConstraint(
            ["confirmed_by_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["from_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["recorded_by_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["to_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ledger_settlements_ledger_state",
        "ledger_settlements",
        ["ledger_id", "state"],
        unique=False,
    )
    op.create_index(
        "uq_ledger_settlements_client",
        "ledger_settlements",
        ["ledger_id", "client_id"],
        unique=True,
        postgresql_where=sa.text("client_id IS NOT NULL"),
    )
    op.create_table(
        "ledger_corrections",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("ledger_id", sa.UUID(), nullable=False),
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("requested_by_participant_id", sa.UUID(), nullable=False),
        sa.Column("justification", sa.String(length=500), nullable=False),
        sa.Column("changes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("state", sa.String(length=10), server_default="PENDING", nullable=False),
        sa.Column("approval_rule", sa.String(length=8), server_default="AUTHOR", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "approval_rule IN ('AUTHOR', 'FALLBACK')", name="ck_ledger_corrections_rule"
        ),
        sa.CheckConstraint(
            "state IN ('PENDING', 'APPROVED', 'REJECTED', 'WITHDRAWN', 'EXPIRED', 'SUPERSEDED')",
            name="ck_ledger_corrections_state",
        ),
        sa.CheckConstraint(
            "char_length(justification) BETWEEN 10 AND 500",
            name="ck_ledger_corrections_justification",
        ),
        sa.ForeignKeyConstraint(["expense_id"], ["ledger_expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ledger_id"], ["ledgers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["requested_by_participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ledger_corrections_due", "ledger_corrections", ["state", "expires_at"], unique=False
    )
    op.create_index(
        "ix_ledger_corrections_expense", "ledger_corrections", ["expense_id", "state"], unique=False
    )
    op.create_table(
        "ledger_expense_payers",
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=False),
        sa.Column("amount_paisa", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("amount_paisa > 0", name="ck_ledger_expense_payers_amount"),
        sa.ForeignKeyConstraint(["expense_id"], ["ledger_expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("expense_id", "participant_id", name="ledger_expense_payers_pkey"),
    )
    op.create_index(
        "ix_ledger_expense_payers_participant",
        "ledger_expense_payers",
        ["participant_id"],
        unique=False,
    )
    op.create_table(
        "ledger_expense_revisions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=10), nullable=False),
        sa.Column("actor_participant_id", sa.UUID(), nullable=True),
        sa.Column("correction_id", sa.UUID(), nullable=True),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("migrated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(action = 'CORRECTED') = (correction_id IS NOT NULL)",
            name="ck_ledger_expense_revisions_correction",
        ),
        sa.CheckConstraint(
            "action IN ('CREATED', 'EDITED', 'DELETED', 'RESTORED', 'CORRECTED')",
            name="ck_ledger_expense_revisions_action",
        ),
        sa.ForeignKeyConstraint(["expense_id"], ["ledger_expenses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("expense_id", "version", name="uq_ledger_expense_revisions_version"),
    )
    op.create_table(
        "ledger_expense_shares",
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=False),
        sa.Column("share_paisa", sa.BigInteger(), nullable=False),
        sa.Column("input_value", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.CheckConstraint("share_paisa >= 0", name="ck_ledger_expense_shares_share"),
        sa.ForeignKeyConstraint(["expense_id"], ["ledger_expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("expense_id", "participant_id", name="ledger_expense_shares_pkey"),
    )
    op.create_index(
        "ix_ledger_expense_shares_participant",
        "ledger_expense_shares",
        ["participant_id"],
        unique=False,
    )
    op.create_table(
        "ledger_settlement_events",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("settlement_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=14), nullable=False),
        sa.Column("actor_participant_id", sa.UUID(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("migrated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('RECORDED', 'CONFIRMED', 'REJECTED', 'VOIDED', 'VOID_REQUESTED')",
            name="ck_ledger_settlement_events_action",
        ),
        sa.ForeignKeyConstraint(["settlement_id"], ["ledger_settlements.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ledger_settlement_events_settlement",
        "ledger_settlement_events",
        ["settlement_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "ledger_correction_approvals",
        sa.Column("correction_id", sa.UUID(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=False),
        sa.Column("decision", sa.String(length=8), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "decision IN ('APPROVE', 'REJECT')", name="ck_ledger_correction_approvals_decision"
        ),
        sa.ForeignKeyConstraint(["correction_id"], ["ledger_corrections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["participant_id"], ["ledger_participants.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint(
            "correction_id", "participant_id", name="ledger_correction_approvals_pkey"
        ),
    )


MIGRATE = """
-- 1b. refuse to start on corrupt data: every live legacy expense's shares must add up (CST-M03)
DO $$
DECLARE bad uuid;
BEGIN
  SELECT e.tour_id INTO bad
  FROM expenses e LEFT JOIN expense_shares s ON s.expense_id = e.id
  GROUP BY e.id, e.tour_id, e.amount_paisa
  HAVING COALESCE(sum(s.share_paisa), 0) <> e.amount_paisa
  LIMIT 1;
  IF bad IS NOT NULL THEN
    RAISE EXCEPTION 'ledger migration aborted: tour % has an expense whose shares do not add up', bad;
  END IF;
END $$;

-- 2. one TOUR ledger per confirmed tour; the tour's range becomes a per-person-per-day plan (CS-05)
INSERT INTO ledgers (id, kind, tour_id, title, start_date, end_date, state, seq, version,
                     plan_source, budget_basis, budget_min_paisa, budget_max_paisa, created_at, updated_at)
SELECT gen_random_uuid(), 'TOUR', t.id,
       CASE WHEN char_length(t.title) >= 2 THEN left(t.title, 80) ELSE rpad(t.title, 2, '.') END,
       CASE WHEN t.start_date IS NOT NULL AND t.end_date IS NOT NULL THEN t.start_date END,
       CASE WHEN t.start_date IS NOT NULL AND t.end_date IS NOT NULL THEN t.end_date END,
       'OPEN', 0, 1,
       'TOUR_RANGE',
       CASE WHEN t.budget_min_bdt > 0 AND t.budget_max_bdt >= t.budget_min_bdt THEN 'PER_PERSON_PER_DAY' END,
       CASE WHEN t.budget_min_bdt > 0 AND t.budget_max_bdt >= t.budget_min_bdt THEN t.budget_min_bdt::bigint * 100 END,
       CASE WHEN t.budget_min_bdt > 0 AND t.budget_max_bdt >= t.budget_min_bdt THEN t.budget_max_bdt::bigint * 100 END,
       now(), now()
FROM tours t
WHERE t.confirmed_at IS NOT NULL;

-- 3. participants: every member's latest membership, plus anyone named in a money row without one
CREATE TEMP TABLE _ledger_people ON COMMIT DROP AS
WITH money_people AS (
    SELECT e.tour_id, e.author_id AS user_id FROM expenses e
    UNION SELECT e.tour_id, e.paid_by FROM expenses e
    UNION SELECT e.tour_id, s.user_id FROM expense_shares s JOIN expenses e ON e.id = s.expense_id
    UNION SELECT s.tour_id, s.from_user FROM settlements s
    UNION SELECT s.tour_id, s.to_user FROM settlements s
    UNION SELECT s.tour_id, s.marked_by FROM settlements s
), latest AS (
    SELECT DISTINCT ON (m.tour_id, m.user_id) m.tour_id, m.user_id, m.role, m.state, m.joined_at, m.ended_at
    FROM tour_members m
    ORDER BY m.tour_id, m.user_id, (m.state IN ('ACTIVE', 'INACTIVE')) DESC, m.joined_at DESC
), everyone AS (
    SELECT l.tour_id, l.user_id, l.role, l.state, l.joined_at, l.ended_at FROM latest l
    UNION ALL
    SELECT p.tour_id, p.user_id, 'TOURMATE', 'LEFT', now(), now()
    FROM money_people p
    WHERE NOT EXISTS (SELECT 1 FROM latest l WHERE l.tour_id = p.tour_id AND l.user_id = p.user_id)
)
SELECT x.*, g.id AS ledger_id,
       row_number() OVER (PARTITION BY x.tour_id ORDER BY x.joined_at, x.user_id) - 1 AS position
FROM everyone x JOIN ledgers g ON g.tour_id = x.tour_id;

INSERT INTO ledger_participants (id, ledger_id, kind, user_id, role, label, position, default_weight,
                                 include_in_new, joined_at, left_at, created_at, updated_at)
SELECT gen_random_uuid(), p.ledger_id, 'MEMBER', p.user_id,
       CASE p.role WHEN 'CREATOR' THEN 'OWNER' WHEN 'CO_ORGANIZER' THEN 'ORGANISER' ELSE 'PARTICIPANT' END,
       left(COALESCE(NULLIF(split_part(btrim(u.display_name), ' ', 1), ''), 'Traveller'), 60),
       p.position, 1,
       p.state IN ('ACTIVE', 'INACTIVE'), p.joined_at,
       CASE WHEN p.state IN ('ACTIVE', 'INACTIVE') THEN NULL ELSE COALESCE(p.ended_at, now()) END,
       now(), now()
FROM _ledger_people p JOIN users u ON u.id = p.user_id;

UPDATE ledgers g SET owner_participant_id = p.id
FROM ledger_participants p
WHERE p.ledger_id = g.id AND p.role = 'OWNER' AND p.left_at IS NULL AND g.kind = 'TOUR';

CREATE TEMP TABLE _ledger_who ON COMMIT DROP AS
SELECT g.tour_id, p.user_id, p.id AS participant_id, g.id AS ledger_id
FROM ledger_participants p JOIN ledgers g ON g.id = p.ledger_id
WHERE g.kind = 'TOUR';
CREATE INDEX ON _ledger_who (tour_id, user_id);

-- 4. expenses with the same ids; EQUAL when the shares differ by at most one paisa, EXACT otherwise
INSERT INTO ledger_expenses (id, ledger_id, author_participant_id, description, amount_paisa, category,
                             incurred_on, split_method, rotation, version, deleted_at, created_at, updated_at)
SELECT e.id, w.ledger_id, w.participant_id,
       CASE WHEN char_length(e.description) >= 2 THEN e.description ELSE rpad(e.description, 2, '.') END,
       e.amount_paisa, e.category, (e.created_at AT TIME ZONE 'Asia/Dhaka')::date,
       CASE WHEN (SELECT max(s.share_paisa) - min(s.share_paisa) FROM expense_shares s WHERE s.expense_id = e.id) <= 1
            THEN 'EQUAL' ELSE 'EXACT' END,
       0,
       GREATEST(e.version, (SELECT count(*) FROM expense_history h WHERE h.expense_id = e.id))::int,
       e.deleted_at, e.created_at, e.updated_at
FROM expenses e JOIN _ledger_who w ON w.tour_id = e.tour_id AND w.user_id = e.author_id;

INSERT INTO ledger_expense_payers (expense_id, participant_id, amount_paisa)
SELECT e.id, w.participant_id, e.amount_paisa
FROM expenses e JOIN _ledger_who w ON w.tour_id = e.tour_id AND w.user_id = e.paid_by;

INSERT INTO ledger_expense_shares (expense_id, participant_id, share_paisa)
SELECT s.expense_id, w.participant_id, s.share_paisa
FROM expense_shares s JOIN expenses e ON e.id = s.expense_id
JOIN _ledger_who w ON w.tour_id = e.tour_id AND w.user_id = s.user_id;

INSERT INTO ledger_expense_revisions (id, expense_id, version, action, actor_participant_id, snapshot, migrated, created_at)
SELECT gen_random_uuid(), h.expense_id,
       row_number() OVER (PARTITION BY h.expense_id ORDER BY h.created_at, h.id),
       CASE WHEN h.before = '{}'::jsonb THEN 'CREATED'
            WHEN h.after ? 'deleted' THEN 'DELETED' ELSE 'EDITED' END,
       w.participant_id,
       jsonb_build_object('before', h.before, 'after', h.after, 'legacy', true),
       true, h.created_at
FROM expense_history h JOIN expenses e ON e.id = h.expense_id
LEFT JOIN _ledger_who w ON w.tour_id = e.tour_id AND w.user_id = h.actor_id;

-- 5. settlements were counted when marked: CONFIRMED by the receiver, with migrated events
INSERT INTO ledger_settlements (id, ledger_id, from_participant_id, to_participant_id, amount_paisa, state,
                                recorded_by_participant_id, confirmed_by_participant_id, confirmed_at,
                                paid_on, version, created_at, updated_at)
SELECT s.id, f.ledger_id, f.participant_id, t.participant_id, s.amount_paisa, 'CONFIRMED',
       COALESCE(m.participant_id, f.participant_id), t.participant_id, s.created_at,
       (s.created_at AT TIME ZONE 'Asia/Dhaka')::date, 1, s.created_at, s.created_at
FROM settlements s
JOIN _ledger_who f ON f.tour_id = s.tour_id AND f.user_id = s.from_user
JOIN _ledger_who t ON t.tour_id = s.tour_id AND t.user_id = s.to_user
LEFT JOIN _ledger_who m ON m.tour_id = s.tour_id AND m.user_id = s.marked_by;

INSERT INTO ledger_settlement_events (id, settlement_id, action, actor_participant_id, migrated, created_at)
SELECT gen_random_uuid(), s.id, a.action, CASE a.action WHEN 'RECORDED' THEN s.recorded_by_participant_id
                                                       ELSE s.confirmed_by_participant_id END, true, s.created_at
FROM ledger_settlements s CROSS JOIN (VALUES ('RECORDED'), ('CONFIRMED')) AS a(action);

-- 6. one ledger.migrated event per ledger
INSERT INTO ledger_events (ledger_id, seq, kind, payload, created_at)
SELECT g.id, 1, 'ledger.migrated', jsonb_build_object('tour_id', g.tour_id), now() FROM ledgers g WHERE g.kind = 'TOUR';
UPDATE ledgers SET seq = 1 WHERE kind = 'TOUR';

-- 7. every member's balance must be unchanged
DO $$
DECLARE differences bigint; missing bigint; first_tour uuid;
BEGIN
  SELECT count(*) INTO missing FROM (
    SELECT e.id FROM expenses e WHERE e.tour_id IN (SELECT tour_id FROM ledgers WHERE kind = 'TOUR')
    EXCEPT SELECT id FROM ledger_expenses
    UNION ALL
    SELECT s.id FROM settlements s WHERE s.tour_id IN (SELECT tour_id FROM ledgers WHERE kind = 'TOUR')
    EXCEPT SELECT id FROM ledger_settlements
  ) gone;
  IF missing > 0 THEN
    RAISE EXCEPTION 'ledger migration lost % expense or settlement rows', missing;
  END IF;
  WITH old_lines AS (
      SELECT e.tour_id, e.paid_by AS user_id, e.amount_paisa AS amount FROM expenses e WHERE e.deleted_at IS NULL
      UNION ALL SELECT e.tour_id, s.user_id, -s.share_paisa FROM expense_shares s JOIN expenses e ON e.id = s.expense_id WHERE e.deleted_at IS NULL
      UNION ALL SELECT s.tour_id, s.from_user, s.amount_paisa FROM settlements s
      UNION ALL SELECT s.tour_id, s.to_user, -s.amount_paisa FROM settlements s
  ), old_net AS (
      SELECT tour_id, user_id, sum(amount) AS net FROM old_lines GROUP BY 1, 2
  ), new_lines AS (
      SELECT p.participant_id, p.amount_paisa AS amount FROM ledger_expense_payers p JOIN ledger_expenses e ON e.id = p.expense_id WHERE e.deleted_at IS NULL
      UNION ALL SELECT s.participant_id, -s.share_paisa FROM ledger_expense_shares s JOIN ledger_expenses e ON e.id = s.expense_id WHERE e.deleted_at IS NULL
      UNION ALL SELECT s.from_participant_id, s.amount_paisa FROM ledger_settlements s WHERE s.state = 'CONFIRMED'
      UNION ALL SELECT s.to_participant_id, -s.amount_paisa FROM ledger_settlements s WHERE s.state = 'CONFIRMED'
  ), new_net AS (
      SELECT w.tour_id, w.user_id, sum(n.amount) AS net FROM new_lines n JOIN _ledger_who w ON w.participant_id = n.participant_id GROUP BY 1, 2
  )
  SELECT count(*), min(mismatch.tour_id::text)::uuid INTO differences, first_tour FROM (
      (SELECT o.tour_id, o.user_id, o.net FROM old_net o JOIN ledgers g ON g.tour_id = o.tour_id WHERE o.net <> 0
       EXCEPT SELECT tour_id, user_id, net FROM new_net WHERE net <> 0)
      UNION ALL
      (SELECT tour_id, user_id, net FROM new_net WHERE net <> 0
       EXCEPT SELECT o.tour_id, o.user_id, o.net FROM old_net o WHERE o.net <> 0)
  ) mismatch;
  IF differences > 0 THEN
    RAISE EXCEPTION 'ledger migration changed % balances (first: tour %); nothing was migrated', differences, first_tour;
  END IF;
END $$;
"""

LEGACY_READ_ONLY = """
CREATE OR REPLACE FUNCTION tour_budget_tables_read_only() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
  RAISE EXCEPTION '% is read-only: the tour budget moved to the ledgers module (0026_ledgers)', TG_TABLE_NAME
    USING ERRCODE = 'check_violation';
END $$;
"""


def upgrade() -> None:
    _create_tables()
    op.execute(AMOUNTS_ADD_UP + APPEND_ONLY)
    for sql in AMOUNTS_TRIGGERS.values():
        op.execute(sql)
    for table in APPEND_ONLY_TABLES:
        op.execute(append_only_trigger(table))
    op.execute(FORMER_PARTICIPANT)
    for table in TABLES:
        _lock_down(table)
    op.execute(MIGRATE)
    op.execute(LEGACY_READ_ONLY)
    for table in LEGACY:
        op.execute(
            f"CREATE TRIGGER {table}_read_only BEFORE INSERT OR UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION tour_budget_tables_read_only()"
        )


def downgrade() -> None:
    for table in LEGACY:
        op.execute(f"DROP TRIGGER IF EXISTS {table}_read_only ON {table}")
    op.execute("DROP FUNCTION IF EXISTS tour_budget_tables_read_only()")
    op.execute("SET LOCAL abhijatri.ledger_purge = 'on'")
    for table in reversed(TABLES):
        op.drop_table(table)
    for function in (
        "ledger_expense_amounts_add_up",
        "ledger_rows_are_append_only",
        "ledger_participant_account_gone",
    ):
        op.execute(f"DROP FUNCTION IF EXISTS {function}() CASCADE")
