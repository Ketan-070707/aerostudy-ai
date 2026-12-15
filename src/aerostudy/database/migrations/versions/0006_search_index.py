"""Search index: passages cut along units, full-text index (FTS5) and embeddings.

``search_fts`` is an external-content FTS5 table over ``search_chunks``, kept in step by
triggers (they also run for rows deleted by the cascade from ``documents``). Accents are
ignored (``remove_diacritics 2``), so « mecanique » finds « mécanique ».

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "search_sources",
        sa.Column(
            "document_id",
            sa.Integer,
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "search_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer,
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("unit_position", sa.Integer, nullable=False),
        sa.Column("unit_kind", sa.String(16), nullable=False),
        sa.Column("unit_ref", sa.String(300), nullable=False),
        sa.Column("chapter", sa.String(300), nullable=True),
        sa.Column("heading", sa.String(300), nullable=True),
        sa.Column("ordinal", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
    )
    op.create_index("ix_search_chunks_document_id", "search_chunks", ["document_id"])
    op.create_table(
        "search_vectors",
        sa.Column(
            "chunk_id",
            sa.Integer,
            sa.ForeignKey("search_chunks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("model", sa.String(200), nullable=False),
        sa.Column("dimensions", sa.Integer, nullable=False),
        sa.Column("vector", sa.LargeBinary, nullable=False),
    )
    op.create_index("ix_search_vectors_model", "search_vectors", ["model"])
    op.execute(
        "CREATE VIRTUAL TABLE search_fts USING fts5("
        "text, chapter, heading, content='search_chunks', content_rowid='id', "
        "tokenize='unicode61 remove_diacritics 2')"
    )
    op.execute(
        "CREATE TRIGGER search_chunks_ai AFTER INSERT ON search_chunks BEGIN "
        "INSERT INTO search_fts(rowid, text, chapter, heading) "
        "VALUES (new.id, new.text, new.chapter, new.heading); "
        "END"
    )
    op.execute(
        "CREATE TRIGGER search_chunks_ad AFTER DELETE ON search_chunks BEGIN "
        "INSERT INTO search_fts(search_fts, rowid, text, chapter, heading) "
        "VALUES ('delete', old.id, old.text, old.chapter, old.heading); "
        "END"
    )
    op.execute(
        "CREATE TRIGGER search_chunks_au AFTER UPDATE ON search_chunks BEGIN "
        "INSERT INTO search_fts(search_fts, rowid, text, chapter, heading) "
        "VALUES ('delete', old.id, old.text, old.chapter, old.heading); "
        "INSERT INTO search_fts(rowid, text, chapter, heading) "
        "VALUES (new.id, new.text, new.chapter, new.heading); "
        "END"
    )


def downgrade() -> None:
    for trigger in ("search_chunks_au", "search_chunks_ad", "search_chunks_ai"):
        op.execute(f"DROP TRIGGER IF EXISTS {trigger}")
    op.execute("DROP TABLE IF EXISTS search_fts")
    op.drop_index("ix_search_vectors_model", "search_vectors")
    op.drop_table("search_vectors")
    op.drop_index("ix_search_chunks_document_id", "search_chunks")
    op.drop_table("search_chunks")
    op.drop_table("search_sources")
