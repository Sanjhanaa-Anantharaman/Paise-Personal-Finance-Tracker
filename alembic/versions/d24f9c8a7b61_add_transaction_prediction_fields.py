"""add transaction prediction fields

Revision ID: d24f9c8a7b61
Revises: 61f0bf032d96
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d24f9c8a7b61"
down_revision: str | Sequence[str] | None = "61f0bf032d96"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.add_column(sa.Column("predicted_category", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("corrected_category", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("confidence", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "needs_review",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_column("needs_review")
        batch_op.drop_column("confidence")
        batch_op.drop_column("corrected_category")
        batch_op.drop_column("predicted_category")
