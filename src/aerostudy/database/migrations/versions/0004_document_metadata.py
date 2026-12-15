"""Documents get their metadata: subject, type, chapter, date, favourite, confirmation.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.add_column(sa.Column("subject", sa.String(120), nullable=True))
        batch.add_column(sa.Column("doc_type", sa.String(16), nullable=True))
        batch.add_column(sa.Column("chapter", sa.String(300), nullable=True))
        batch.add_column(sa.Column("doc_date", sa.Date, nullable=True))
        batch.add_column(
            sa.Column("favorite", sa.Boolean, nullable=False, server_default=sa.false())
        )
        batch.add_column(
            sa.Column("metadata_confirmed", sa.Boolean, nullable=False, server_default=sa.false())
        )
        batch.create_index("ix_documents_subject", ["subject"])


def downgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.drop_index("ix_documents_subject")
        for column in (
            "metadata_confirmed",
            "favorite",
            "doc_date",
            "chapter",
            "doc_type",
            "subject",
        ):
            batch.drop_column(column)
