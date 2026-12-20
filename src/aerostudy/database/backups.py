"""Database backups: before every migration, at regular intervals, before a restore.

Backups are consistent copies made with SQLite's online backup API (safe while the WAL
journal is active), checked with ``PRAGMA integrity_check`` right after being written.
File names carry the date and the reason, so the folder itself is the backup list:
``aerostudy-20261214-153000-123456-auto.db``.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final

from aerostudy.core.errors import BackupError, InvalidBackupError

_log = logging.getLogger(__name__)

REASONS: Final = ("auto", "pre-migration", "pre-restore", "manual")
_NAME: Final = re.compile(
    r"^aerostudy-(?P<stamp>\d{8}-\d{6}-\d{6})-(?P<reason>auto|pre-migration|pre-restore|manual)"
    r"(?:-(?P<tag>[A-Za-z0-9_.]+))?\.db$"
)
_STAMP: Final = "%Y%m%d-%H%M%S-%f"


@dataclass(frozen=True)
class BackupInfo:
    path: Path
    created_at: datetime
    reason: str
    tag: str

    @property
    def size_bytes(self) -> int:
        return self.path.stat().st_size


def parse_backup_name(path: Path) -> BackupInfo | None:
    match = _NAME.match(path.name)
    if match is None:
        return None
    created = datetime.strptime(match["stamp"], _STAMP)
    return BackupInfo(path, created, match["reason"], match["tag"] or "")


SIDECARS: Final = ("-wal", "-shm", "-journal")


def copy_database(source: Path, target: Path) -> None:
    """Consistent copy of a live SQLite database (WAL included), as one self-contained file.

    The copy leaves WAL mode: a WAL database opened read-only (backup check) creates
    ``-wal``/``-shm`` files it can never clean up.
    """
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")


def remove_sidecars(database: Path) -> None:
    """Delete the journal files SQLite may leave next to ``database``."""
    for suffix in SIDECARS:
        database.with_name(database.name + suffix).unlink(missing_ok=True)


def check_backup(path: Path) -> None:
    """Raise :class:`InvalidBackupError` unless ``path`` is a sound AeroStudy database."""
    if not path.is_file():
        raise InvalidBackupError(f"{path} does not exist")
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            result = conn.execute("PRAGMA integrity_check").fetchone()
            if result is None or result[0] != "ok":
                raise InvalidBackupError(f"{path} failed integrity check: {result}")
            has_version = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='alembic_version'"
            ).fetchone()
    except sqlite3.DatabaseError as exc:
        raise InvalidBackupError(f"{path} is not a SQLite database: {exc}") from exc
    if has_version is None:
        raise InvalidBackupError(f"{path} is not an AeroStudy database (no alembic_version)")


class BackupManager:
    """Creates, lists, rotates and restores backups of one database file."""

    def __init__(
        self, database_file: Path, backups_dir: Path, keep_auto: int = 10, keep_other: int = 5
    ) -> None:
        if keep_auto < 1 or keep_other < 1:
            raise ValueError("at least one backup of each kind must be kept")
        self.database_file = database_file
        self.backups_dir = backups_dir
        self.keep_auto = keep_auto
        self.keep_other = keep_other

    def list(self) -> list[BackupInfo]:
        """Backups found in the folder, newest first."""
        if not self.backups_dir.is_dir():
            return []
        infos = [
            info for p in self.backups_dir.glob("aerostudy-*.db") if (info := parse_backup_name(p))
        ]
        return sorted(infos, key=lambda i: i.created_at, reverse=True)

    def latest(self, reason: str | None = None) -> BackupInfo | None:
        return next((i for i in self.list() if reason is None or i.reason == reason), None)

    def create(self, reason: str, tag: str = "", now: datetime | None = None) -> BackupInfo:
        """Copy the database, verify the copy, then apply the rotation."""
        if reason not in REASONS:
            raise ValueError(f"unknown backup reason {reason!r}")
        if not self.database_file.is_file():
            raise BackupError(f"no database to back up at {self.database_file}")
        safe_tag = re.sub(r"[^A-Za-z0-9_.]", "_", tag)
        stamp = (now or datetime.now()).strftime(_STAMP)
        name = f"aerostudy-{stamp}-{reason}" + (f"-{safe_tag}" if safe_tag else "") + ".db"
        target = self.backups_dir / name
        try:
            self.backups_dir.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise BackupError(f"backup {target} already exists")
            copy_database(self.database_file, target)
            check_backup(target)
        except (OSError, sqlite3.Error, InvalidBackupError) as exc:
            target.unlink(missing_ok=True)
            _log.exception("Backup (%s) failed", reason)
            raise BackupError(f"backup failed: {exc}") from exc
        info = parse_backup_name(target)
        assert info is not None
        _log.info("Backup created: %s", target.name)
        self.rotate()
        return info

    def is_due(self, interval: timedelta, now: datetime | None = None) -> bool:
        """``True`` if no regular backup is younger than ``interval``."""
        last = self.latest("auto")
        return last is None or (now or datetime.now()) - last.created_at >= interval

    def rotate(self) -> list[Path]:
        """Delete the oldest backups beyond the limits; returns the deleted files."""
        deleted: list[Path] = []
        for reason in REASONS:
            keep = self.keep_auto if reason == "auto" else self.keep_other
            for info in [i for i in self.list() if i.reason == reason][keep:]:
                try:
                    info.path.unlink()
                    remove_sidecars(info.path)
                    deleted.append(info.path)
                except OSError:
                    _log.exception("Cannot delete old backup %s", info.path)
        self._tidy_sidecars()
        return deleted

    def _tidy_sidecars(self) -> None:
        """Remove the empty journal files left by backups made before they were single-file."""
        for info in self.list():
            wal = info.path.with_name(info.path.name + "-wal")
            try:
                if wal.exists() and wal.stat().st_size == 0:
                    remove_sidecars(info.path)
            except OSError:
                _log.warning("Cannot tidy the journal files of %s", info.path.name)

    def restore(self, backup: Path) -> BackupInfo | None:
        """Replace the database content with ``backup``.

        The caller must have closed every connection to the database first. The current
        database, if any, is backed up (``pre-restore``) before anything is replaced; that backup
        is returned so the user can undo.
        """
        check_backup(backup)
        safety = self.create("pre-restore") if self.database_file.is_file() else None
        try:
            copy_database(backup, self.database_file)
        except (OSError, sqlite3.Error) as exc:
            _log.exception("Restore from %s failed", backup)
            raise BackupError(f"restore failed: {exc}") from exc
        _log.info("Database restored from %s", backup.name)
        return safety
