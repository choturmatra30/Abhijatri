"""An optional WhatsApp, Telegram or Messenger group link on a tour (#316).

Three empty columns on ``tours``: nothing is rewritten, and the running version ignores them.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0038_tour_external_group"
down_revision: str | None = "0037_trip_cost_sharing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK = "fk_tours_external_group_set_by"


def upgrade() -> None:
    op.add_column("tours", sa.Column("external_group_url", sa.String(300), nullable=True))
    op.add_column("tours", sa.Column("external_group_set_by", sa.UUID(), nullable=True))
    op.add_column("tours", sa.Column("external_group_set_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(FK, "tours", "users", ["external_group_set_by"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint(FK, "tours", type_="foreignkey")
    for column in ("external_group_set_at", "external_group_set_by", "external_group_url"):
        op.drop_column("tours", column)
