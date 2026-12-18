"""create budgets

Revision ID: c1a8d7e4f290
Revises: d24f9c8a7b61
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c1a8d7e4f290"
down_revision: str | Sequence[str] | None = "d24f9c8a7b61"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "budgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("monthly_limit", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category", name="uq_budgets_user_category"),
    )


def downgrade() -> None:
    op.drop_table("budgets")
