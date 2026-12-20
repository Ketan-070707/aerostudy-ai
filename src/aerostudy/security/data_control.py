"""Export every piece of user data to a ZIP archive, and delete it all (docs/SPEC.md §8.19).

Qt-free and testable on a temporary folder. The live database is never zipped as is: the
caller gives a function that writes a consistent snapshot (SQLite online backup).
Deletion only runs once every service is stopped (database and log closed) and only on a
folder that really looks like an AeroStudy data folder.
"""

from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final

from aerostudy import __version__
from aerostudy.core.errors import DataControlError, TaskCancelledError
from aerostudy.core.paths import AppPaths
from aerostudy.core.tasks import TaskContext

_log = logging.getLogger(__name__)

MANIFEST: Final = "AEROSTUDY_EXPORT.json"
DATABASE_IN_ZIP: Final = "aerostudy.db"
# Files of a data folder: at least one must be there before anything is deleted.
MARKERS: Final = ("settings.json", "aerostudy.db", "logs", "backups")


@dataclass(frozen=True)
class ExportResult:
    archive: Path
    files: int
    size_bytes: int


def _is_inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except ValueError:
        return False
    return True


def _live_database_files(paths: AppPaths) -> set[Path]:
    db = paths.database_file
    return {db, db.with_name(db.name + "-wal"), db.with_name(db.name + "-shm")}


def files_to_export(paths: AppPaths) -> list[Path]:
    """Every file of the data folder, except the live database (snapshot added instead)
    and the folder of earlier exports."""
    skipped = {p.resolve() for p in _live_database_files(paths)}
    skipped.add((paths.data_dir / "noor_api.json").resolve())
    exports = paths.exports_dir
    found: list[Path] = []
    for root, _dirs, names in os.walk(paths.data_dir):
        folder = Path(root)
        if _is_inside(folder, exports):
            continue
        for name in sorted(names):
            path = folder / name
            if path.resolve() not in skipped and path.is_file():
                found.append(path)
    return sorted(found)


def default_archive_name(now: datetime | None = None) -> str:
    moment = now or datetime.now()
    return f"AeroStudy-export-{moment:%Y%m%d-%H%M%S}.zip"


def export_data(
    paths: AppPaths,
    archive: Path,
    snapshot_database: Callable[[Path], None],
    task: TaskContext | None = None,
) -> ExportResult:
    """Write every user file to ``archive`` (created through a temporary file, so a failed
    or cancelled export never leaves a half-written archive)."""
    archive = archive.expanduser()
    if archive.suffix.lower() != ".zip":
        archive = archive.with_suffix(".zip")
    if _is_inside(archive, paths.data_dir):
        # It would be deleted together with the data it is meant to keep.
        raise DataControlError(str(archive), message_key="error.export_inside_data")
    if not archive.parent.is_dir():
        raise DataControlError(str(archive.parent), message_key="error.export_folder")
    files = files_to_export(paths)
    total = len(files) + 1
    partial = archive.with_name(archive.name + ".part")
    try:
        with tempfile.TemporaryDirectory(prefix="aerostudy-export-") as scratch:
            snapshot = Path(scratch) / DATABASE_IN_ZIP
            has_database = paths.database_file.is_file()
            if has_database:
                snapshot_database(snapshot)
            with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                names: list[str] = []
                if has_database:
                    zf.write(snapshot, DATABASE_IN_ZIP)
                    names.append(DATABASE_IN_ZIP)
                for done, path in enumerate(files, start=1):
                    if task is not None:
                        task.check_cancelled()
                        task.report(done / total)
                    name = path.relative_to(paths.data_dir).as_posix()
                    zf.write(path, name)
                    names.append(name)
                manifest = {
                    "app": "AeroStudy AI",
                    "version": __version__,
                    "created": datetime.now().isoformat(timespec="seconds"),
                    "system": platform.platform(),
                    "files": names,
                }
                zf.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
        partial.replace(archive)
    except TaskCancelledError:
        partial.unlink(missing_ok=True)
        raise
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise DataControlError(str(error), message_key="error.export_failed") from error
    size = archive.stat().st_size
    _log.info("Data exported: %d files, %d bytes", len(names), size)
    return ExportResult(archive, len(names), size)


def check_deletable(data_dir: Path) -> None:
    """Refuse anything that is not clearly an AeroStudy data folder."""
    folder = data_dir.resolve()
    home = Path.home().resolve()
    forbidden = {home, Path(folder.anchor).resolve()}
    for variable in ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "ProgramFiles"):
        value = os.environ.get(variable)
        if value:
            forbidden.add(Path(value).resolve())
    if folder in forbidden or not folder.is_dir():
        raise DataControlError(str(folder), message_key="error.delete_refused", path=str(folder))
    if not any((folder / marker).exists() for marker in MARKERS):
        raise DataControlError(str(folder), message_key="error.delete_refused", path=str(folder))


def delete_all_data(data_dir: Path) -> list[Path]:
    """Delete the whole data folder. Returns what could not be removed (empty = all gone).

    Call it only after every service has stopped: an open file cannot be deleted on Windows.
    """
    check_deletable(data_dir)
    leftovers: list[Path] = []

    def remember(_function: object, path: str, _error: object) -> None:
        leftovers.append(Path(path))

    shutil.rmtree(data_dir, onexc=remember)
    return leftovers
