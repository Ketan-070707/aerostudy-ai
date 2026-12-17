"""Keep a citation even when the original document is later removed."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("flash_cards", sa.Column("source", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("flash_cards", "source")
