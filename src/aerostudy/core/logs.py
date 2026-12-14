"""Logging: rotating log file, ``crash.log`` for uncaught errors, secrets never written.

- ``logs/aerostudy.log``: rotating (1 MB x 5 files), UTF-8.
- ``logs/crash.log``: every uncaught exception (main thread and other threads) and every
  fatal or critical Qt message, with its traceback. The interface layer forwards Qt messages
  through :func:`log_qt_message` (this module never imports Qt).
- A filter masks anything that looks like an API key or a bearer token.
"""

from __future__ import annotations

import logging
import re
import sys
import threading
import traceback
from collections.abc import Callable
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import Final
from urllib.parse import urlsplit, urlunsplit

from aerostudy.core.paths import AppPaths

LOGGER_NAME: Final = "aerostudy"
MAX_BYTES: Final = 1_000_000
BACKUP_COUNT: Final = 5
_FORMAT: Final = "%(asctime)s %(levelname)-7s [%(threadName)s] %(name)s: %(message)s"

_SECRET_PATTERNS: Final = (
    re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"(?i)\b(api[_-]?key|token|secret|password)\b(\s*[=:]\s*)\S+"),
)

ExceptHook = Callable[[type[BaseException], BaseException, TracebackType | None], object]
ThreadHook = Callable[[threading.ExceptHookArgs], object]


def safe_url(url: str) -> str:
    """URL without user name, password, query or fragment (where secrets usually hide)."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        port = f":{parts.port}" if parts.port else ""
    except ValueError:
        return "***"
    if ":" in host:  # IPv6 literal
        host = f"[{host}]"
    return urlunsplit((parts.scheme, host + port, parts.path, "", ""))


def redact(text: str) -> str:
    """Mask API keys, bearer tokens and ``key=value`` secrets."""
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)
        else:
            text = pattern.sub("***", text)
    return text


class RedactingFormatter(logging.Formatter):
    """Formats the record, then masks secrets in the whole line (message and traceback)."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def append_crash(crash_log: Path, origin: str, details: str) -> None:
    """Append one entry to ``crash.log``. Never raises: a crash report must not crash."""
    stamp = datetime.now().isoformat(timespec="seconds")
    entry = f"===== {stamp} [{origin}]\n{redact(details).rstrip()}\n\n"
    try:
        crash_log.parent.mkdir(parents=True, exist_ok=True)
        with crash_log.open("a", encoding="utf-8") as f:
            f.write(entry)
    except OSError:
        logging.getLogger(LOGGER_NAME).exception("Cannot write crash.log")


class LoggingSession:
    """Installed logging configuration; :meth:`close` restores the previous state."""

    def __init__(self, paths: AppPaths, level: int = logging.INFO) -> None:
        self.paths = paths
        paths.logs_dir.mkdir(parents=True, exist_ok=True)
        self.handler = RotatingFileHandler(
            paths.log_file, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        self.handler.setFormatter(RedactingFormatter(_FORMAT))
        self.logger = logging.getLogger(LOGGER_NAME)
        self._previous_level = self.logger.level
        self.logger.setLevel(level)
        self.logger.addHandler(self.handler)
        self._previous_excepthook: ExceptHook = sys.excepthook
        self._previous_threadhook: ThreadHook = threading.excepthook
        sys.excepthook = self._excepthook
        threading.excepthook = self._threadhook
        self._closed = False

    def _excepthook(
        self,
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        details = "".join(traceback.format_exception(exc_type, exc, tb))
        self.logger.critical("Uncaught exception: %s", exc, exc_info=(exc_type, exc, tb))
        append_crash(self.paths.crash_log, "main thread", details)

    def _threadhook(self, args: threading.ExceptHookArgs) -> None:
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread is not None else "unknown thread"
        details = "".join(
            traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
        )
        self.logger.critical("Uncaught exception in thread %s: %s", name, args.exc_value)
        append_crash(self.paths.crash_log, f"thread {name}", details)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        sys.excepthook = self._previous_excepthook
        threading.excepthook = self._previous_threadhook
        self.logger.removeHandler(self.handler)
        self.logger.setLevel(self._previous_level)
        self.handler.close()


def setup_logging(paths: AppPaths, level: int = logging.INFO) -> LoggingSession:
    """Start logging into the data folder and install the crash hooks."""
    return LoggingSession(paths, level)


_QT_LEVELS: Final = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "critical": logging.CRITICAL,
    "fatal": logging.CRITICAL,
}


def log_qt_message(crash_log: Path, level: str, message: str, context: str = "") -> None:
    """Record a Qt message (called by the interface's ``qInstallMessageHandler``).

    ``level`` is one of ``debug``, ``info``, ``warning``, ``critical``, ``fatal``.
    Critical and fatal messages also go to ``crash.log``.
    """
    normalized = level.lower()
    log_level = _QT_LEVELS.get(normalized, logging.WARNING)
    text = f"{message} ({context})" if context else message
    logging.getLogger(f"{LOGGER_NAME}.qt").log(log_level, "%s", text)
    if normalized in ("critical", "fatal"):
        append_crash(crash_log, f"qt {normalized}", text)
