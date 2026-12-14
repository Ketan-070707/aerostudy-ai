"""Helpers to test migrations with extra (test-only) revisions."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from aerostudy.database import migrate

# Test-only revision added on top of the real head (whatever it is).
TEST_REVISION = "9000_test"
HEAD = migrate.head_revision()

_VALID_TEMPLATE = """
import sqlalchemy as sa
from alembic import op

revision = "{test}"
down_revision = "{head}"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("test_notes", sa.Column("id", sa.Integer, primary_key=True))
    op.execute("INSERT INTO app_meta (key, value) VALUES ('migrated_to', '{test}')")


def downgrade():
    op.drop_table("test_notes")
"""

_BROKEN_TEMPLATE = """
import sqlalchemy as sa
from alembic import op

revision = "{test}"
down_revision = "{head}"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("half_done", sa.Column("id", sa.Integer, primary_key=True))
    op.execute("DELETE FROM app_meta")
    raise RuntimeError("simulated failure in the middle of a migration")


def downgrade():
    pass
"""

VALID_0002 = _VALID_TEMPLATE.replace("{test}", TEST_REVISION).replace("{head}", HEAD)
BROKEN_0002 = _BROKEN_TEMPLATE.replace("{test}", TEST_REVISION).replace("{head}", HEAD)

AddRevision = Callable[[str], Path]


@pytest.fixture
def add_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AddRevision:
    """Copy the real migrations to a temporary folder and add a test revision on top."""
    folder = tmp_path / "migrations"
    shutil.copytree(migrate.MIGRATIONS_DIR, folder, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(migrate, "MIGRATIONS_DIR", folder)

    def add(source: str) -> Path:
        target = folder / "versions" / f"{TEST_REVISION}.py"
        target.write_text(source, encoding="utf-8")
        return target

    return add
