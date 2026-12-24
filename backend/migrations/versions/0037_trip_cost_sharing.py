"""Sharing the real costs after a trip, and the staff queue for them (#267).

``ledgers.feedback_outcome`` closes the question once: ``SHARED`` or ``DECLINED``. Until then the places and the
destination chosen for the offer wait on the ledger and are emptied with it. A candidate gains its origin, the
eight-category totals, places visited, the plan it is compared with and the staff decision. ``trip_key`` is a keyed
one-way digest (never an account id) that stops a second quick form for the same trip dates.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0037_trip_cost_sharing"
down_revision: str | None = "0036_review_places"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "ledger_feedback_candidates"
EMPTY_LIST = sa.text("'[]'::jsonb")
EMPTY_OBJECT = sa.text("'{}'::jsonb")
CHECKS = {
    "ck_ledger_feedback_origin": "origin IN ('LEDGER', 'QUICK_FORM')",
    "ck_ledger_feedback_trip_key": "(origin = 'QUICK_FORM') = (trip_key IS NOT NULL)",
    "ck_ledger_feedback_sealed_unused": "NOT (sealed AND status = 'USED')",
    "ck_ledger_feedback_dismiss_reason": "status <> 'DISMISSED' OR decision_reason IS NOT NULL",
}


def upgrade() -> None:
    op.add_column("ledgers", sa.Column("feedback_outcome", sa.String(8), nullable=True))
    op.add_column("ledgers", sa.Column("feedback_destination_id", sa.UUID(), nullable=True))
    op.add_column("ledgers", sa.Column("feedback_place_ids", postgresql.JSONB(), nullable=False, server_default=EMPTY_LIST))
    op.create_check_constraint("ck_ledgers_feedback_outcome", "ledgers", "feedback_outcome IS NULL OR feedback_outcome IN ('SHARED', 'DECLINED')")
    # Ledgers answered before this release keep their answer, so nobody is asked again and nothing is shared twice.
    op.execute(
        """
        UPDATE ledgers SET feedback_outcome = CASE
            WHEN EXISTS (SELECT 1 FROM ledger_events e WHERE e.ledger_id = ledgers.id AND e.kind = 'feedback.shared') THEN 'SHARED'
            ELSE 'DECLINED' END
        WHERE feedback_offered_at IS NULL
          AND EXISTS (SELECT 1 FROM ledger_events e WHERE e.ledger_id = ledgers.id AND e.kind IN ('feedback.shared', 'feedback.declined'))
        """
    )
    op.add_column(TABLE, sa.Column("origin", sa.String(10), nullable=False, server_default="LEDGER"))
    op.add_column(TABLE, sa.Column("trip_key", sa.LargeBinary(), nullable=True))
    op.add_column(TABLE, sa.Column("category_detail_bdt", postgresql.JSONB(), nullable=False, server_default=EMPTY_OBJECT))
    op.add_column(TABLE, sa.Column("visited_place_ids", postgresql.JSONB(), nullable=False, server_default=EMPTY_LIST))
    op.add_column(TABLE, sa.Column("plan_comparison", postgresql.JSONB(), nullable=True))
    op.add_column(TABLE, sa.Column("sealed", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column(TABLE, sa.Column("decided_by", sa.UUID(), nullable=True))
    op.add_column(TABLE, sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(TABLE, sa.Column("decision_reason", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("price_record_ids", postgresql.JSONB(), nullable=False, server_default=EMPTY_LIST))
    op.execute(f"UPDATE {TABLE} SET decision_reason = 'Dismissed before reasons were recorded' WHERE status = 'DISMISSED'")
    op.create_foreign_key("fk_ledger_feedback_decided_by", TABLE, "users", ["decided_by"], ["id"], ondelete="SET NULL")
    for name, rule in CHECKS.items():
        op.create_check_constraint(name, TABLE, rule)
    op.create_index("uq_ledger_feedback_trip_key", TABLE, ["trip_key"], unique=True, postgresql_where=sa.text("trip_key IS NOT NULL"))
    op.create_index("ix_ledger_feedback_status_created", TABLE, ["status", sa.text("created_at DESC"), sa.text("id DESC")])


def downgrade() -> None:
    op.drop_index("ix_ledger_feedback_status_created", table_name=TABLE)
    op.drop_index("uq_ledger_feedback_trip_key", table_name=TABLE, postgresql_where=sa.text("trip_key IS NOT NULL"))
    for name in CHECKS:
        op.drop_constraint(name, TABLE, type_="check")
    op.drop_constraint("fk_ledger_feedback_decided_by", TABLE, type_="foreignkey")
    for column in ("price_record_ids", "decision_reason", "decided_at", "decided_by", "sealed", "plan_comparison", "visited_place_ids", "category_detail_bdt", "trip_key", "origin"):
        op.drop_column(TABLE, column)
    op.drop_constraint("ck_ledgers_feedback_outcome", "ledgers", type_="check")
    for column in ("feedback_place_ids", "feedback_destination_id", "feedback_outcome"):
        op.drop_column("ledgers", column)
