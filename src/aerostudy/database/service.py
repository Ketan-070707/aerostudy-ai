"""Database life cycle: open, migrate safely, periodic backups, restore.

Rules (CLAUDE.md, golden rule 6):
- an existing database is always backed up before a migration;
- a failed migration is rolled back and leaves the data untouched;
- a restore first backs up the current database, then migrates the restored one if needed.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

import aerostudy
from aerostudy.core.errors import MigrationError
from aerostudy.database import migrate
from aerostudy.database.backups import BackupInfo, BackupManager, check_backup, copy_database
from aerostudy.database.engine import Database
from aerostudy.database.models import AppMeta

_log = logging.getLogger(__name__)


class DatabaseService:
    def __init__(
        self,
        database_file: Path,
        backups_dir: Path,
        keep_auto: int = 10,
        keep_other: int = 5,
    ) -> None:
        self.database_file = database_file
        self.backups = BackupManager(database_file, backups_dir, keep_auto, keep_other)
        self._db: Database | None = None
        self.last_migration_backup: BackupInfo | None = None

    @property
    def db(self) -> Database:
        if self._db is None:
            raise RuntimeError("database is not open")
        return self._db

    def open(self) -> Database:
        """Open (or create) the database and bring its schema to the latest version."""
        existed = self.database_file.is_file() and self.database_file.stat().st_size > 0
        self.database_file.parent.mkdir(parents=True, exist_ok=True)
        db = Database(self.database_file)
        try:
            self._migrate(db, existed)
            self._record_open(db)
        except BaseException:
            db.close()
            raise
        self._db = db
        return db

    def _migrate(self, db: Database, existed: bool) -> None:
        current = migrate.current_revision(db.engine)
        head = migrate.head_revision()
        if current == head:
            return
        if existed:
            if current is not None and current not in migrate.known_revisions():
                migrate.upgrade(db.engine)  # raises DatabaseNewerError, nothing is touched
            # Consistent copy (SQLite online backup API) before any schema change.
            self.last_migration_backup = self.backups.create(
                "pre-migration", tag=f"{current or 'none'}_to_{head}"
            )
        try:
            migrate.upgrade(db.engine)
        except MigrationError:
            if self.last_migration_backup is not None:
                _log.error(
                    "Migration failed; backup made just before: %s",
                    self.last_migration_backup.path,
                )
            raise

    @staticmethod
    def _record_open(db: Database) -> None:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with db.session() as session:
            existing = {m.key: m for m in session.scalars(select(AppMeta))}
            if "created_at" not in existing:
                session.add(AppMeta(key="created_at", value=now))
                session.add(AppMeta(key="created_with_version", value=aerostudy.__version__))
            for key, value in (
                ("last_opened_at", now),
                ("last_opened_version", aerostudy.__version__),
            ):
                if key in existing:
                    existing[key].value = value
                else:
                    session.add(AppMeta(key=key, value=value))

    def meta(self) -> dict[str, str]:
        with self.db.session() as session:
            return {m.key: m.value for m in session.scalars(select(AppMeta))}

    def backup_if_due(self, interval: timedelta) -> BackupInfo | None:
        """Regular backup when the last one is older than ``interval``."""
        if not self.backups.is_due(interval):
            return None
        # The online backup API copies a consistent snapshot while connections stay open,
        # so this can run in a background task.
        return self.backups.create("auto")

    def snapshot(self, target: Path) -> None:
        """Consistent copy of the live database into ``target`` (used by the data export)."""
        copy_database(self.database_file, target)

    def restore(self, backup: Path) -> BackupInfo | None:
        """Restore ``backup``; returns the safety copy of the database it replaced."""
        check_backup(backup)  # before closing anything: an invalid file changes nothing
        if self._db is not None:
            self._db.close()
            self._db = None
        safety = self.backups.restore(backup)
        self.open()
        return safety

    def close(self) -> None:
        if self._db is not None:
            self._db.close()
            self._db = None
