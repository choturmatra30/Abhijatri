"""Cost Splitter: a cancel request on a confirmed payment can be withdrawn or declined (issue #123).

Revision ID: 0027_settlement_void_answers
Revises: 0026_ledgers
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0027_settlement_void_answers"
down_revision: str | None = "0026_ledgers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "ledger_settlement_events"
NAME = "ck_ledger_settlement_events_action"
OLD = "action IN ('RECORDED', 'CONFIRMED', 'REJECTED', 'VOIDED', 'VOID_REQUESTED')"
NEW = "action IN ('RECORDED', 'CONFIRMED', 'REJECTED', 'VOIDED', 'VOID_REQUESTED', 'VOID_WITHDRAWN', 'VOID_DECLINED')"


def upgrade() -> None:
    op.drop_constraint(NAME, TABLE, type_="check")
    op.create_check_constraint(NAME, TABLE, NEW)


def downgrade() -> None:
    # The rows are append-only history; going back would lose them, so refuse instead of deleting.
    bind = op.get_bind()
    count = bind.exec_driver_sql(
        f"SELECT count(*) FROM {TABLE} WHERE action IN ('VOID_WITHDRAWN', 'VOID_DECLINED')"
    ).scalar_one()
    if count:
        raise RuntimeError(f"{count} withdrawn or declined cancel requests exist; downgrading would break their history")
    op.drop_constraint(NAME, TABLE, type_="check")
    op.create_check_constraint(NAME, TABLE, OLD)
