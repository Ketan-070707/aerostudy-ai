"""Upgrade a real previous schema in an isolated profile, including a workbook marker."""

from pathlib import Path

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.database.service import DatabaseService
from aerostudy.revision.sheets import Sheets


def test_previous_schema_preserves_sheet_and_backup(isolated_data_dir: Path) -> None:
    path = isolated_data_dir / "aerostudy.db"
    previous = Database(path)
    try:
        migrate.upgrade(previous.engine, "0012")
        key = Sheets(previous).save(None, "Essai", "Révision fictive")
    finally:
        previous.close()
    service = DatabaseService(path, isolated_data_dir / "backups")
    try:
        current = service.open()
        assert migrate.current_revision(current.engine) == migrate.head_revision()
        assert Sheets(current).read(key) == "Révision fictive"
        backup = service.last_migration_backup
        assert backup and backup.path.is_file()
        snapshot = Database(backup.path)
        try:
            assert migrate.current_revision(snapshot.engine) == "0012"
            assert Sheets(snapshot).read(key) == "Révision fictive"
        finally:
            snapshot.close()
    finally:
        service.close()
