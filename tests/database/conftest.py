"""Helpers to test migrations with extra (test-only) revisions."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from aerostudy.database import migrate

VALID_0002 = """
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("test_notes", sa.Column("id", sa.Integer, primary_key=True))
    op.execute("INSERT INTO app_meta (key, value) VALUES ('migrated_to', '0002')")


def downgrade():
    op.drop_table("test_notes")
"""

BROKEN_0002 = """
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("half_done", sa.Column("id", sa.Integer, primary_key=True))
    op.execute("DELETE FROM app_meta")
    raise RuntimeError("simulated failure in the middle of a migration")


def downgrade():
    pass
"""

AddRevision = Callable[[str], Path]


@pytest.fixture
def add_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AddRevision:
    """Copy the real migrations to a temporary folder and add a test revision 0002."""
    folder = tmp_path / "migrations"
    shutil.copytree(migrate.MIGRATIONS_DIR, folder, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(migrate, "MIGRATIONS_DIR", folder)

    def add(source: str) -> Path:
        target = folder / "versions" / "0002_test.py"
        target.write_text(source, encoding="utf-8")
        return target

    return add
