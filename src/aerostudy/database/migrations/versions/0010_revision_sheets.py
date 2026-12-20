"""Local revision sheets, including their inline references."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "revision_sheets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("markdown", sa.Text, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("revision_sheets")
