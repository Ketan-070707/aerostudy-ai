"""Units get OCR confidence, chapter, math zones and tables; add the import queue.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "document_units",
        sa.Column("source", sa.String(8), nullable=False, server_default="text"),
    )
    op.add_column("document_units", sa.Column("ocr_confidence", sa.Float, nullable=True))
    op.add_column("document_units", sa.Column("chapter", sa.String(300), nullable=True))
    op.add_column("document_units", sa.Column("math_zones", sa.Text, nullable=True))
    op.add_column("document_units", sa.Column("tables", sa.Text, nullable=True))
    op.add_column(
        "documents",
        sa.Column("ocr_attempts", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "import_queue",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("path", sa.Text, nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("import_queue")
    with op.batch_alter_table("documents") as batch:
        batch.drop_column("ocr_attempts")
    with op.batch_alter_table("document_units") as batch:
        for column in ("tables", "math_zones", "chapter", "ocr_confidence", "source"):
            batch.drop_column(column)
