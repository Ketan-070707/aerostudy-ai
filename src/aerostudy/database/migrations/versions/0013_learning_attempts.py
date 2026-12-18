"""Store graded practice outcomes and reserve one row per submitted exam question."""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("exam_id", sa.Integer, sa.ForeignKey("exam_attempts.id", ondelete="CASCADE")),
        sa.Column("position", sa.Integer),
        sa.Column("chapter", sa.String, nullable=False),
        sa.Column("topic", sa.String, nullable=False),
        sa.Column("answered", sa.DateTime, nullable=False),
        sa.Column("fraction", sa.Float),
        sa.Column("error", sa.String),
        sa.UniqueConstraint("exam_id", "position"),
    )


def downgrade() -> None:
    op.drop_table("learning_attempts")
