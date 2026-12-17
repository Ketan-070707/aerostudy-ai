"""Decks, scheduled cards and immutable rating history. Times are UTC."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "flash_decks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("subject", sa.String, nullable=False),
        sa.Column("chapter", sa.String, nullable=False),
        sa.UniqueConstraint("subject", "chapter"),
    )
    op.create_table(
        "flash_cards",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "deck_id",
            sa.Integer,
            sa.ForeignKey("flash_decks.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("front", sa.Text, nullable=False),
        sa.Column("back", sa.Text, nullable=False),
        sa.Column("image", sa.LargeBinary),
        sa.Column("due", sa.DateTime, nullable=False, index=True),
        sa.Column("state", sa.Text, nullable=False),
    )
    op.create_table(
        "flash_reviews",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "card_id",
            sa.Integer,
            sa.ForeignKey("flash_cards.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("reviewed", sa.DateTime, nullable=False),
        sa.Column("rating", sa.Integer, nullable=False),
        sa.Column("first", sa.Boolean, nullable=False),
    )


def downgrade() -> None:
    for name in ("flash_reviews", "flash_cards", "flash_decks"):
        op.drop_table(name)
