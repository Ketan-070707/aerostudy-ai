import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

from aerostudy.core.errors import BackupError, InvalidBackupError
from aerostudy.database import migrate
from aerostudy.database.backups import BackupManager, check_backup, parse_backup_name
from aerostudy.database.engine import Database

T0 = datetime(2026, 12, 14, 15, 30, 0)


def make_db(path: Path, marker: str = "original") -> None:
    database = Database(path)
    try:
        migrate.upgrade(database.engine)
        with database.engine.begin() as conn:
            conn.execute(
                text("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('marker', :m)"),
                {"m": marker},
            )
    finally:
        database.close()


def marker_of(path: Path) -> str:
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT value FROM app_meta WHERE key='marker'").fetchone()[0]


@pytest.fixture
def manager(isolated_data_dir: Path) -> BackupManager:
    db_file = isolated_data_dir / "aerostudy.db"
    make_db(db_file)
    return BackupManager(db_file, isolated_data_dir / "backups", keep_auto=3, keep_other=2)


def test_create_and_parse(manager: BackupManager) -> None:
    info = manager.create("manual", tag="before exam!", now=T0)
    assert info.path.name == "aerostudy-20261214-153000-000000-manual-before_exam_.db"
    assert info.reason == "manual" and info.created_at == T0
    assert marker_of(info.path) == "original"
    assert info.size_bytes > 0
    assert parse_backup_name(info.path) == info


def test_unknown_names_are_ignored(manager: BackupManager) -> None:
    manager.backups_dir.mkdir(parents=True, exist_ok=True)
    (manager.backups_dir / "aerostudy-notes.db").write_text("x", encoding="utf-8")
    (manager.backups_dir / "photo.png").write_text("x", encoding="utf-8")
    assert manager.list() == []


def test_backup_of_live_wal_database_is_consistent(isolated_data_dir: Path) -> None:
    db_file = isolated_data_dir / "live.db"
    database = Database(db_file)
    try:
        migrate.upgrade(database.engine)
        with database.engine.begin() as conn:
            conn.execute(text("INSERT INTO app_meta (key, value) VALUES ('marker', 'in wal')"))
        # The connection stays open: the row may still be only in the -wal file.
        info = BackupManager(db_file, isolated_data_dir / "b").create("manual")
        assert marker_of(info.path) == "in wal"
    finally:
        database.close()


def test_rotation_per_reason(manager: BackupManager) -> None:
    for i in range(5):
        manager.create("auto", now=T0 + timedelta(hours=i))
        manager.create("pre-migration", now=T0 + timedelta(hours=i, minutes=1))
    autos = [i for i in manager.list() if i.reason == "auto"]
    pre = [i for i in manager.list() if i.reason == "pre-migration"]
    assert [i.created_at for i in autos] == [T0 + timedelta(hours=h) for h in (4, 3, 2)]
    assert len(pre) == 2


def test_is_due(manager: BackupManager) -> None:
    day = timedelta(hours=24)
    assert manager.is_due(day, now=T0)
    manager.create("auto", now=T0)
    assert not manager.is_due(day, now=T0 + timedelta(hours=23))
    assert manager.is_due(day, now=T0 + timedelta(hours=24))
    manager.create("manual", now=T0 + timedelta(hours=30))  # manual backups do not count
    assert manager.is_due(day, now=T0 + timedelta(hours=30))


def test_create_without_database_fails(tmp_path: Path) -> None:
    with pytest.raises(BackupError):
        BackupManager(tmp_path / "missing.db", tmp_path / "b").create("auto")


def test_same_timestamp_is_refused(manager: BackupManager) -> None:
    manager.create("auto", now=T0)
    with pytest.raises(BackupError):
        manager.create("auto", now=T0)


def test_invalid_reason_and_limits(manager: BackupManager, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        manager.create("weekly")
    with pytest.raises(ValueError):
        BackupManager(tmp_path / "a.db", tmp_path, keep_auto=0)


@pytest.mark.parametrize("content", [b"not a database at all", b""])
def test_check_backup_rejects_garbage(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "fake.db"
    path.write_bytes(content)
    with pytest.raises(InvalidBackupError):
        check_backup(path)


def test_check_backup_rejects_foreign_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "other.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE x (id INTEGER)")
    with pytest.raises(InvalidBackupError):
        check_backup(path)
    with pytest.raises(InvalidBackupError):
        check_backup(tmp_path / "missing.db")


def test_restore_replaces_content_and_keeps_safety_copy(manager: BackupManager) -> None:
    backup = manager.create("manual", now=T0)
    make_db(manager.database_file, marker="changed")
    safety = manager.restore(backup.path)
    assert marker_of(manager.database_file) == "original"
    assert safety is not None and safety.reason == "pre-restore"
    assert marker_of(safety.path) == "changed"


def test_restore_invalid_file_changes_nothing(manager: BackupManager, tmp_path: Path) -> None:
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"garbage")
    with pytest.raises(InvalidBackupError):
        manager.restore(bad)
    assert marker_of(manager.database_file) == "original"
    assert manager.list() == []


def test_backup_is_a_single_file(tmp_path: Path) -> None:
    from aerostudy.database.service import DatabaseService

    service = DatabaseService(tmp_path / "aerostudy.db", tmp_path / "backups")
    service.open()
    try:
        info = service.backups.create("manual")
        assert sorted(p.name for p in (tmp_path / "backups").iterdir()) == [info.path.name]
        # Leftovers of the older two-file backups are tidied at the next rotation.
        for suffix in ("-wal", "-shm"):
            info.path.with_name(info.path.name + suffix).write_bytes(b"")
        BackupManager(tmp_path / "aerostudy.db", tmp_path / "backups").rotate()
        assert sorted(p.name for p in (tmp_path / "backups").iterdir()) == [info.path.name]
    finally:
        service.close()


def test_backup_with_uri_characters(tmp_path: Path) -> None:
    db = tmp_path / "source.db"
    make_db(db)
    manager = BackupManager(db, tmp_path / "été #1 %23")
    backup = manager.create("manual")
    make_db(db, "changed")
    manager.restore(backup.path)
    assert marker_of(db) == "original"
    assert not (tmp_path / "été ").exists()
