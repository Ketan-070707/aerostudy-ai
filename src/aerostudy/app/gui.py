"""Graphical entry point: ``aerostudy`` (installed script) or ``python -m aerostudy``."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QMessageLogContext,
    Qt,
    QtMsgType,
    qInstallMessageHandler,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from aerostudy.app import bootstrap
from aerostudy.app.bootstrap import Services
from aerostudy.core.config import ConfigStore
from aerostudy.core.errors import AeroStudyError
from aerostudy.core.i18n import Translator
from aerostudy.core.logs import log_qt_message
from aerostudy.core.paths import AppPaths
from aerostudy.security.data_control import delete_all_data
from aerostudy.ui.ai_status import AiStatusWatcher, Checker, ollama_checker
from aerostudy.ui.bridge import EventBridge
from aerostudy.ui.context import UiContext
from aerostudy.ui.first_run import FirstRunWizard
from aerostudy.ui.main_window import MainWindow
from aerostudy.ui.search_controller import EmbedderFactory, SearchController, ollama_embedder
from aerostudy.ui.settings_controller import SettingsController
from aerostudy.ui.theme import ASSETS, ThemeManager

_log = logging.getLogger(__name__)

_QT_LEVELS = {
    QtMsgType.QtDebugMsg: "debug",
    QtMsgType.QtInfoMsg: "info",
    QtMsgType.QtWarningMsg: "warning",
    QtMsgType.QtCriticalMsg: "critical",
    QtMsgType.QtFatalMsg: "fatal",
}


def install_qt_message_handler(services: Services) -> None:
    """Send Qt's own messages to the AeroStudy log (and crash.log when critical)."""
    crash_log = services.paths.crash_log

    def handler(kind: QtMsgType, context: QMessageLogContext, message: str) -> None:
        where = f"{context.file}:{context.line}" if context.file else ""
        log_qt_message(crash_log, _QT_LEVELS.get(kind, "warning"), message, where)

    qInstallMessageHandler(handler)


def build_context(
    app: QApplication,
    services: Services,
    checker: Checker | None = None,
    embedder_factory: EmbedderFactory = ollama_embedder,
) -> UiContext:
    """Theme, AI watcher (not started), settings controller and search (indexing started).
    ``checker`` and ``embedder_factory`` replace the real Ollama in tests and screenshots."""
    settings = services.config.settings
    theme = ThemeManager(app, settings.appearance.theme)
    theme.reduce_animations = settings.appearance.reduce_animations
    checker = checker or ollama_checker(
        lambda: services.config.settings.ai.ollama_url,
        lambda: services.config.settings.ai.chat_model,
    )
    watcher = AiStatusWatcher(services.tasks, checker, services.translator.t("task.ai_status"))
    controller = SettingsController(services, theme, watcher, app)
    events = EventBridge(services.events, app)
    search = SearchController(services, events, controller, watcher, embedder_factory, app)
    search.request()  # passages of documents imported before this version, new vectors…
    return UiContext(services, theme, watcher, events, controller, search)


def build_ui(
    app: QApplication,
    services: Services,
    checker: Checker | None = None,
    embedder_factory: EmbedderFactory = ollama_embedder,
) -> tuple[UiContext, MainWindow]:
    """Context and main window (not shown), without the first-run assistant."""
    ctx = build_context(app, services, checker, embedder_factory)
    return ctx, MainWindow(ctx)


def start_interface(
    app: QApplication, services: Services, checker: Checker | None = None
) -> tuple[UiContext, MainWindow]:
    """What the user sees at start: the first-run assistant once, then the main window."""
    ctx = build_context(app, services, checker)
    ctx.ai.start()
    if not services.config.settings.general.first_run_done:
        # Before the main window: a language chosen here applies to the whole interface.
        FirstRunWizard(ctx).exec()
    window = MainWindow(ctx)
    window.show()
    return ctx, window


def _show_start_error(error: AeroStudyError) -> None:
    language = "fr"
    try:
        language = ConfigStore(AppPaths.from_environment().config_file).load().general.language
    except Exception:  # noqa: BLE001 - the message must be shown even if the settings are broken
        _log.debug("Settings unreadable while reporting a start error", exc_info=True)
    tr = Translator(language)
    QMessageBox.critical(None, tr.t("startup.failed_title"), tr.error_message(error))


APP_USER_MODEL_ID = "AeroStudy.AeroStudyAI"


def set_windows_app_id() -> None:
    """Own taskbar identity: without it, Windows groups the window under ``pythonw.exe``
    and shows Python's icon."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]
    except (AttributeError, OSError):
        _log.warning("Could not set the Windows application id", exc_info=True)


def app_icon() -> QIcon:
    return QIcon(str(ASSETS / "app" / "aerostudy.svg"))


def main(argv: Sequence[str] | None = None) -> int:
    set_windows_app_id()
    # The formula view (QtWebEngine, loaded on demand) needs this before the application.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(list(argv) if argv is not None else sys.argv)
    app.setApplicationName("AeroStudy AI")
    app.setOrganizationName("AeroStudy")
    app.setWindowIcon(app_icon())
    try:
        services = bootstrap.start()
    except AeroStudyError as error:
        _show_start_error(error)
        return 1
    install_qt_message_handler(services)
    try:
        ctx, _window = start_interface(app, services)  # the reference keeps the window alive
        code = app.exec()
        ctx.ai.stop()
        ctx.events.close()
    finally:
        qInstallMessageHandler(None)
        services.shutdown()
    if ctx.settings.delete_requested:
        report_deletion(services.translator, delete_data_after_shutdown(services))
    return code


def delete_data_after_shutdown(services: Services) -> list[Path]:
    """Delete the whole data folder; the services must be shut down (files closed).
    Returns what could not be removed."""
    services.shutdown()  # safe twice: makes sure the database and the log are closed
    try:
        return delete_all_data(services.paths.data_dir)
    except AeroStudyError:
        _log.exception("Data deletion refused")
        return [services.paths.data_dir]


def report_deletion(translator: Translator, leftovers: list[Path]) -> None:
    if leftovers:
        QMessageBox.warning(
            None,
            translator.t("privacy.deleted_title"),
            translator.t("privacy.deleted_partly", path=str(leftovers[0])),
        )
    else:
        QMessageBox.information(
            None, translator.t("privacy.deleted_title"), translator.t("privacy.deleted_text")
        )
