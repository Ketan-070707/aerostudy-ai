"""Measurements for the diagnostics screen (docs/SPEC.md §8.20), Qt-free.

Everything shown comes from a real measurement on this computer; what cannot be measured
is returned as ``None`` and shown as « non disponible », never estimated.
"""

from __future__ import annotations

import ctypes
import importlib.metadata
import logging
import os
import platform
import shutil
import sqlite3
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from aerostudy import __version__
from aerostudy.core.paths import AppPaths

_log = logging.getLogger(__name__)

SIZE_GROUPS: Final = ("database", "backups", "documents", "index", "logs", "exports", "other")


@dataclass(frozen=True)
class MemoryInfo:
    working_set_bytes: int  # RAM the process uses now (what the Task Manager shows)
    private_bytes: int  # memory reserved for this process only


def process_memory() -> MemoryInfo | None:
    """Memory of this process (Windows only, through ``GetProcessMemoryInfo``)."""
    if sys.platform != "win32":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    try:
        windll = ctypes.WinDLL  # type: ignore[attr-defined]
        kernel32 = windll("kernel32", use_last_error=True)
        psapi = windll("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        handle = kernel32.GetCurrentProcess()
        ok = psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(handle), ctypes.byref(counters), counters.cb
        )
    except (OSError, AttributeError):
        _log.warning("Process memory cannot be read", exc_info=True)
        return None
    if not ok:
        return None
    return MemoryInfo(int(counters.WorkingSetSize), int(counters.PrivateUsage))


class CpuMeter:
    """Share of the whole processor used by this process since the previous sample."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        cpu_time: Callable[[], float] | None = None,
        cores: int | None = None,
    ) -> None:
        self._clock = clock
        self._cpu_time = cpu_time or _process_cpu_seconds
        self._cores = cores or os.cpu_count() or 1
        self._last = (self._clock(), self._cpu_time())

    def sample(self) -> float | None:
        """Percentage (0-100) of all cores; ``None`` until some time has passed."""
        now, cpu = self._clock(), self._cpu_time()
        last_now, last_cpu = self._last
        self._last = (now, cpu)
        elapsed = now - last_now
        if elapsed <= 0.05:
            return None
        return max(0.0, min(100.0, (cpu - last_cpu) / elapsed / self._cores * 100))


def _process_cpu_seconds() -> float:
    times = os.times()
    return times.user + times.system


def _group_of(path: Path, paths: AppPaths) -> str:
    folders = {
        "backups": paths.backups_dir,
        "documents": paths.documents_dir,
        "index": paths.index_dir,
        "logs": paths.logs_dir,
        "exports": paths.exports_dir,
    }
    for group, folder in folders.items():
        if folder in path.parents:
            return group
    if path.name.startswith(paths.database_file.name):
        return "database"
    return "other"


def data_sizes(paths: AppPaths) -> dict[str, int]:
    """Bytes used in the data folder, per group (unreadable files are skipped)."""
    sizes: dict[str, int] = dict.fromkeys(SIZE_GROUPS, 0)
    for root, _dirs, names in os.walk(paths.data_dir):
        for name in names:
            path = Path(root) / name
            try:
                sizes[_group_of(path, paths)] += path.stat().st_size
            except OSError:
                continue
    return sizes


def human_size(size: int, english: bool) -> str:
    """Size in o / Ko / Mo / Go (B / KB / MB / GB), with the language's decimal sign."""
    units = ("B", "KB", "MB", "GB", "TB") if english else ("o", "Ko", "Mo", "Go", "To")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            text = f"{value:.0f}" if unit == units[0] else f"{value:.1f}"
            return f"{text if english else text.replace('.', ',')} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def disk_free(path: Path) -> int | None:
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return None


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def versions() -> list[tuple[str, str]]:
    """Versions of what AeroStudy runs on (the interface adds Qt's)."""
    rows = [
        ("AeroStudy AI", __version__),
        ("Python", platform.python_version()),
        ("SQLite", sqlite3.sqlite_version),
        ("Windows" if sys.platform == "win32" else platform.system(), platform.version()),
    ]
    for package in ("SQLAlchemy", "alembic"):
        version = _package_version(package)
        if version:
            rows.append((package, version))
    return rows
