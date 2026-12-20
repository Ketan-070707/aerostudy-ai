"""Application start-up and shutdown: builds and wires the core services.

No window is created here: the interface (phase 1, lot B1) receives a ready
:class:`Services` object. Start-up problems that the user should know about (for example a
corrupted settings file) are collected in :attr:`Services.notices` as translated messages.
"""

from __future__ import annotations

import logging
import platform
import sys
from dataclasses import dataclass, field
from datetime import timedelta

import aerostudy
from aerostudy.ai.providers.base import LocalProvider
from aerostudy.ai.providers.ollama import OllamaProvider
from aerostudy.core.config import ConfigStore, Settings
from aerostudy.core.events import EventBus
from aerostudy.core.i18n import Translator
from aerostudy.core.logs import LoggingSession, setup_logging
from aerostudy.core.paths import AppPaths
from aerostudy.core.shortcuts import ShortcutRegistry
from aerostudy.core.tasks import TaskHandle, TaskManager
from aerostudy.database.backups import BackupInfo
from aerostudy.database.service import DatabaseService
from aerostudy.documents.checks import MIB, Limits
from aerostudy.documents.library import ImportReport, Library
from aerostudy.documents.ocr import find_engine
from aerostudy.rag.index import SearchIndex

_log = logging.getLogger(__name__)


def import_limits(settings: Settings) -> Limits:
    """Import bounds from the settings (the other bounds keep their safe defaults)."""
    return Limits(max_file_bytes=settings.data.import_max_mb * MIB)


SHUTDOWN_TIMEOUT_S = 5.0


@dataclass
class Services:
    paths: AppPaths
    logging: LoggingSession
    config: ConfigStore
    translator: Translator
    events: EventBus
    tasks: TaskManager
    database: DatabaseService
    shortcuts: ShortcutRegistry
    library: Library
    search: SearchIndex
    ollama: LocalProvider
    notices: list[str] = field(default_factory=list[str])
    startup_backup: TaskHandle[BackupInfo | None] | None = None
    resumed_import: tuple[TaskHandle[ImportReport], ImportReport] | None = None
    pending_ocr: TaskHandle[int] | None = None
    _stopped: bool = False

    def shutdown(self, timeout: float = SHUTDOWN_TIMEOUT_S) -> bool:
        """Cancel background tasks, close the database, then the log. Returns ``True`` if every
        task stopped in time. Safe to call twice."""
        if self._stopped:
            return True
        self._stopped = True
        self.library.close()  # files still queued are imported at the next start
        self.ollama.stop_all()  # an answer or a download in progress stops at once
        clean = self.tasks.shutdown(wait=True, timeout=timeout)
        freed = self.ollama.release()  # models AeroStudy loaded itself (ADR-008)
        if freed:
            _log.info("Freed the memory of %s", ", ".join(freed))
        self.database.close()
        if clean:
            _log.info("AeroStudy stopped cleanly")
        else:
            _log.warning("AeroStudy stopped with tasks still running after %.1f s", timeout)
        self.logging.close()
        return clean


def start(paths: AppPaths | None = None, max_workers: int = 2) -> Services:
    """Create data folders, start logging, load settings, open and migrate the database
    (with a backup first), start the task service and schedule the regular backup.

    Raises :class:`~aerostudy.core.errors.MigrationError` (or a subclass) if the database
    cannot be brought up to date; the data is left untouched in that case.
    """
    paths = paths or AppPaths.from_environment()
    paths.ensure_dirs()
    log_session = setup_logging(paths)
    database: DatabaseService | None = None
    try:
        _log.info(
            "AeroStudy %s starting (Python %s, %s), data in %s",
            aerostudy.__version__,
            sys.version.split()[0],
            platform.platform(),
            paths.data_dir,
        )
        config = ConfigStore(paths.config_file)
        settings = config.load()
        translator = Translator(settings.general.language)
        notices: list[str] = []
        if config.corrupted_copy is not None:
            notices.append(translator.t("settings.corrupted", path=str(config.corrupted_copy)))
        database = DatabaseService(
            paths.database_file, paths.backups_dir, keep_auto=settings.data.backups_to_keep
        )
        database.open()
        shortcuts = ShortcutRegistry(paths.shortcuts_file)
        shortcuts.load()
        events = EventBus()
        tasks = TaskManager(events, max_workers=max_workers)
        library = Library(
            database.db,
            paths.documents_dir,
            limits=import_limits(config.settings),
            ocr=find_engine,
        )
    except BaseException:
        _log.exception("AeroStudy failed to start")
        if database is not None:
            database.close()
        log_session.close()
        raise
    services = Services(
        paths,
        log_session,
        config,
        translator,
        events,
        tasks,
        database,
        shortcuts,
        library,
        SearchIndex(database.db),
        OllamaProvider(lambda: config.settings.ai.ollama_url),
        notices,
    )
    interval = timedelta(hours=settings.data.backup_interval_hours)
    services.startup_backup = tasks.submit(
        translator.t("task.backup_auto"), lambda ctx: database.backup_if_due(interval)
    )
    services.resumed_import = library.resume(tasks, translator.t("task.import_resume"))
    if library.pending_ocr():
        services.pending_ocr = library.start_pending_ocr(tasks, translator.t("task.ocr_pending"))
    return services
