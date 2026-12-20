"""Locations of AeroStudy files on Windows.

Adapted from noor-local (``noor/system/paths.py``), MIT, same author (see ADR-006).

- User data: ``%APPDATA%\\AeroStudy`` (kept across updates and reinstalls).
  The ``AEROSTUDY_DATA_DIR`` environment variable redirects it (tests, portable use).
- Python environment of the installed app: ``%LOCALAPPDATA%\\AeroStudy\\venv``.
- Never any user data inside the code folder.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from aerostudy.core.errors import PathError

APP_NAME = "AeroStudy"
DATA_DIR_ENV = "AEROSTUDY_DATA_DIR"


def default_data_dir() -> Path:
    """Data folder, honouring the ``AEROSTUDY_DATA_DIR`` override."""
    override = os.environ.get(DATA_DIR_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    appdata = os.environ.get("APPDATA", "").strip()
    base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return base / APP_NAME


def venv_dir() -> Path:
    """Isolated Python environment created by the installer."""
    local = os.environ.get("LOCALAPPDATA", "").strip()
    base = Path(local) if local else Path.home() / "AppData" / "Local"
    return base / APP_NAME / "venv"


@dataclass(frozen=True)
class AppPaths:
    """Every file and folder AeroStudy writes to, derived from one data folder."""

    data_dir: Path

    @classmethod
    def from_environment(cls) -> AppPaths:
        return cls(default_data_dir())

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def documents_dir(self) -> Path:
        """Intact copies of imported course files."""
        return self.data_dir / "documents"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def secrets_dir(self) -> Path:
        """Secrets encrypted by Windows for this user (``security.secrets``)."""
        return self.data_dir / "secrets"

    @property
    def moodle_state_file(self) -> Path:
        """Moodle site, chosen courses and files already brought in (no secret)."""
        return self.data_dir / "moodle.json"

    @property
    def moodle_download_dir(self) -> Path:
        """Temporary downloads from Moodle, emptied after each synchronisation."""
        return self.data_dir / "moodle-download"

    @property
    def config_file(self) -> Path:
        return self.data_dir / "settings.json"

    @property
    def database_file(self) -> Path:
        return self.data_dir / "aerostudy.db"

    @property
    def window_state_file(self) -> Path:
        return self.data_dir / "window.ini"

    @property
    def shortcuts_file(self) -> Path:
        return self.data_dir / "shortcuts.json"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "aerostudy.log"

    @property
    def crash_log(self) -> Path:
        return self.logs_dir / "crash.log"

    def all_dirs(self) -> tuple[Path, ...]:
        return (
            self.data_dir,
            self.logs_dir,
            self.backups_dir,
            self.documents_dir,
            self.index_dir,
            self.exports_dir,
        )

    def ensure_dirs(self) -> None:
        """Create every data folder; raise :class:`PathError` with a clear message on failure."""
        for folder in self.all_dirs():
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise PathError(f"cannot create {folder}: {exc}", path=str(folder)) from exc
