"""Open question marks and approved revision dates."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exam_reviews",
        sa.Column(
            "attempt",
            sa.Integer,
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("position", sa.Integer, primary_key=True),
        sa.Column("points", sa.Float),
        sa.Column("scheduled", sa.Date),
        sa.Column("chapter", sa.String, nullable=False),
        sa.Column("method", sa.String, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("exam_reviews")
