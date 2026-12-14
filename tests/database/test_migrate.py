from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from aerostudy.core.errors import DatabaseNewerError, MigrationError
from aerostudy.database import migrate
from aerostudy.database.engine import Database
from tests.database.conftest import BROKEN_0002, HEAD, TEST_REVISION, VALID_0002, AddRevision


@pytest.fixture
def db(isolated_data_dir: Path) -> Iterator[Database]:
    database = Database(isolated_data_dir / "test.db")
    yield database
    database.close()


def test_empty_database_to_head(db: Database) -> None:
    assert migrate.current_revision(db.engine) is None
    assert migrate.needs_upgrade(db.engine)
    migrate.upgrade(db.engine)
    assert migrate.current_revision(db.engine) == migrate.head_revision()
    assert "app_meta" in inspect(db.engine).get_table_names()
    assert not migrate.needs_upgrade(db.engine)


def test_upgrade_is_idempotent(db: Database) -> None:
    migrate.upgrade(db.engine)
    migrate.upgrade(db.engine)
    assert migrate.current_revision(db.engine) == migrate.head_revision()


def test_every_revision_step_by_step(db: Database) -> None:
    """Base → each revision in order → head, so each step works on the previous schema."""
    revisions = [r.revision for r in reversed(list(migrate.script_directory().walk_revisions()))]
    assert revisions[0] == "0001" and revisions[-1] == HEAD
    for revision in revisions:
        migrate.upgrade(db.engine, revision)
        assert migrate.current_revision(db.engine) == revision


def test_models_match_migrations(db: Database) -> None:
    """The ORM models and the migrated schema describe the same tables and columns."""
    from aerostudy.database.models import Base

    migrate.upgrade(db.engine)
    inspector = inspect(db.engine)
    for table in Base.metadata.sorted_tables:
        columns = {c["name"] for c in inspector.get_columns(table.name)}
        assert columns == {c.name for c in table.columns}, table.name


def test_upgrade_from_previous_revision_keeps_data(db: Database, add_revision: AddRevision) -> None:
    migrate.upgrade(db.engine)  # real head
    with db.engine.begin() as conn:
        conn.execute(text("INSERT INTO app_meta (key, value) VALUES ('kept', 'yes')"))
    add_revision(VALID_0002)
    migrate.upgrade(db.engine)
    assert migrate.current_revision(db.engine) == TEST_REVISION
    with db.engine.connect() as conn:
        rows = {row[0]: row[1] for row in conn.execute(text("SELECT key, value FROM app_meta"))}
    assert rows == {"kept": "yes", "migrated_to": TEST_REVISION}


def test_failed_migration_is_fully_rolled_back(db: Database, add_revision: AddRevision) -> None:
    migrate.upgrade(db.engine)
    with db.engine.begin() as conn:
        conn.execute(text("INSERT INTO app_meta (key, value) VALUES ('kept', 'yes')"))
    add_revision(BROKEN_0002)
    with pytest.raises(MigrationError):
        migrate.upgrade(db.engine)
    assert migrate.current_revision(db.engine) == HEAD
    assert "half_done" not in inspect(db.engine).get_table_names()
    with db.engine.connect() as conn:
        assert conn.execute(text("SELECT value FROM app_meta WHERE key='kept'")).scalar() == "yes"


def test_database_from_newer_version_is_refused(db: Database) -> None:
    migrate.upgrade(db.engine)
    with db.engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    with pytest.raises(DatabaseNewerError):
        migrate.upgrade(db.engine)
    assert migrate.current_revision(db.engine) == "9999"
