import hashlib
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

import aerostudy
from aerostudy.core.errors import DatabaseNewerError, InvalidBackupError, MigrationError
from aerostudy.database import migrate
from aerostudy.database.service import DatabaseService
from tests.database.conftest import BROKEN_0002, HEAD, TEST_REVISION, VALID_0002, AddRevision


@pytest.fixture
def service(isolated_data_dir: Path) -> Iterator[DatabaseService]:
    s = DatabaseService(isolated_data_dir / "aerostudy.db", isolated_data_dir / "backups")
    yield s
    s.close()


def set_marker(service: DatabaseService, value: str) -> None:
    with service.db.engine.begin() as conn:
        conn.execute(
            text("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('marker', :v)"), {"v": value}
        )


def test_new_database_is_created_at_head_without_backup(service: DatabaseService) -> None:
    db = service.open()
    assert migrate.current_revision(db.engine) == migrate.head_revision()
    assert db.pragma("journal_mode") == "wal"
    meta = service.meta()
    assert meta["created_with_version"] == aerostudy.__version__
    assert meta["last_opened_version"] == aerostudy.__version__
    assert service.backups.list() == []


def test_reopen_keeps_creation_date(service: DatabaseService) -> None:
    service.open()
    created = service.meta()["created_at"]
    service.close()
    service.open()
    assert service.meta()["created_at"] == created
    assert service.backups.list() == []  # already at head: no migration, no backup


def test_existing_database_is_backed_up_before_migration(
    service: DatabaseService, add_revision: AddRevision
) -> None:
    service.open()
    set_marker(service, "precious")
    service.close()
    add_revision(VALID_0002)
    db = service.open()
    assert migrate.current_revision(db.engine) == TEST_REVISION
    backup = service.last_migration_backup
    assert backup is not None
    assert backup.reason == "pre-migration" and backup.tag == f"{HEAD}_to_{TEST_REVISION}"
    assert service.meta()["marker"] == "precious"


def test_failed_migration_keeps_data_and_backup(
    service: DatabaseService, add_revision: AddRevision
) -> None:
    service.open()
    set_marker(service, "precious")
    service.close()
    add_revision(BROKEN_0002)
    with pytest.raises(MigrationError):
        service.open()
    assert service.last_migration_backup is not None
    assert service.last_migration_backup.path.is_file()
    # Data untouched: reopen with the real migrations (fixture restores them at teardown).
    from aerostudy.database.engine import Database

    db = Database(service.database_file)
    try:
        assert migrate.current_revision(db.engine) == HEAD
        assert "half_done" not in inspect(db.engine).get_table_names()
        with db.engine.connect() as conn:
            value = conn.execute(text("SELECT value FROM app_meta WHERE key='marker'")).scalar()
        assert value == "precious"
    finally:
        db.close()


def test_newer_database_is_refused_untouched(service: DatabaseService) -> None:
    service.open()
    with service.db.engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    service.close()
    digest = hashlib.sha256(service.database_file.read_bytes()).hexdigest()
    with pytest.raises(DatabaseNewerError):
        service.open()
    assert hashlib.sha256(service.database_file.read_bytes()).hexdigest() == digest
    assert service.backups.list() == []


def test_periodic_backup(service: DatabaseService) -> None:
    service.open()
    day = timedelta(hours=24)
    first = service.backup_if_due(day)
    assert first is not None and first.reason == "auto"
    assert service.backup_if_due(day) is None
    set_marker(service, "still usable after backup")  # engine reconnects transparently
    assert service.meta()["marker"] == "still usable after backup"


def test_restore_round_trip(service: DatabaseService) -> None:
    service.open()
    set_marker(service, "before")
    backup = service.backups.create("manual")
    set_marker(service, "after")
    safety = service.restore(backup.path)
    assert service.meta()["marker"] == "before"
    assert safety is not None
    service.restore(safety.path)  # undo
    assert service.meta()["marker"] == "after"


def test_restore_older_backup_is_migrated(
    service: DatabaseService, add_revision: AddRevision
) -> None:
    service.open()
    set_marker(service, "old schema")
    old = service.backups.create("manual")
    service.close()
    add_revision(VALID_0002)
    service.open()
    service.restore(old.path)
    assert migrate.current_revision(service.db.engine) == TEST_REVISION
    assert service.meta()["marker"] == "old schema"


def test_restore_invalid_file_keeps_database_open(service: DatabaseService, tmp_path: Path) -> None:
    service.open()
    set_marker(service, "safe")
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"nope")
    with pytest.raises(InvalidBackupError):
        service.restore(bad)
    assert service.meta()["marker"] == "safe"
