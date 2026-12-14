"""Privacy section: what is stored and where, what is processed, what can leave this
computer, and the user's own controls (export everything, delete everything).

Texts describe this version only; each phase that adds a processing updates them.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.config import Settings
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskState
from aerostudy.security.data_control import ExportResult, default_archive_name, export_data
from aerostudy.ui.components import secondary_button, set_tone

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

LOCAL_HOSTS: Final = frozenset({"localhost", "127.0.0.1", "::1"})
STORED: Final = ("settings", "database", "backups", "logs", "window", "shortcuts")


def is_local_url(url: str) -> bool:
    return (urlsplit(url).hostname or "").lower() in LOCAL_HOSTS


def _title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("CardTitle")
    return label


def _text(text: str, name: str = "Secondary") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


class DeleteConfirmation(QDialog):
    """Deleting everything needs the word typed in full: no single click can do it."""

    def __init__(self, ctx: UiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = ctx.t
        self.word = t("privacy.delete_word")
        self.setWindowTitle(t("privacy.delete_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        explanation = QLabel(t("privacy.delete_text", path=str(ctx.services.paths.data_dir)))
        explanation.setWordWrap(True)
        prompt = QLabel(t("privacy.delete_prompt", word=self.word))
        prompt.setWordWrap(True)
        self.field = QLineEdit()
        self.field.setAccessibleName(prompt.text())
        buttons = QDialogButtonBox()
        self.delete_button = buttons.addButton(
            t("privacy.delete_confirm"), QDialogButtonBox.ButtonRole.DestructiveRole
        )
        self.delete_button.setObjectName("DangerButton")
        buttons.addButton(t("privacy.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        self.delete_button.setEnabled(False)
        self.field.textChanged.connect(self._check)
        self.delete_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        for widget in (explanation, prompt, self.field, buttons):
            layout.addWidget(widget)
        self.setMinimumWidth(480)

    def _check(self, text: str) -> None:
        self.delete_button.setEnabled(text.strip() == self.word)


class PrivacyPanel(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._export_task: int | None = None
        self._export_target: Path | None = None
        # Replaced in tests: no file dialog, no confirmation window.
        self.choose_archive: Callable[[], Path | None] = self._ask_archive
        self.confirm_delete: Callable[[], bool] = self._ask_delete
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        layout.addWidget(_title(t("privacy.stored_title")))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        for row, item in enumerate(STORED):
            name = QLabel(t(f"privacy.stored.{item}"))
            grid.addWidget(name, row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(_text(t(f"privacy.stored.{item}_detail")), row, 1)
        layout.addLayout(grid)
        layout.addSpacing(4)
        layout.addWidget(_text(t("privacy.where")))
        where = QHBoxLayout()
        folder = QLabel(str(ctx.services.paths.data_dir))  # one line: never cut inside the path
        folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        where.addWidget(folder, 1)
        where.addWidget(secondary_button(t("settings.open_folder"), self._open_folder))
        layout.addLayout(where)

        layout.addSpacing(12)
        layout.addWidget(_title(t("privacy.processing_title")))
        layout.addWidget(_text(t("privacy.processing_text")))

        layout.addSpacing(12)
        layout.addWidget(_title(t("privacy.outside_title")))
        layout.addWidget(_text(t("privacy.outside_text")))
        self.remote_warning = _text("")
        set_tone(self.remote_warning, "warning")
        layout.addWidget(self.remote_warning)

        layout.addSpacing(12)
        layout.addWidget(_title(t("privacy.control_title")))
        layout.addWidget(_text(t("privacy.control_text")))
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.export_button = secondary_button(t("privacy.export"), self.start_export)
        self.delete_button = secondary_button(t("privacy.delete"), self.request_deletion)
        self.delete_button.setObjectName("DangerButton")
        buttons.addWidget(self.export_button)
        buttons.addWidget(self.delete_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.export_status = _text("")
        self.export_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.export_status.hide()
        layout.addWidget(self.export_status)

        ctx.settings.changed.connect(self._on_settings_changed)
        ctx.events.task_finished.connect(self._on_task_finished)
        self._show_remote_warning(ctx.settings.settings.ai.ollama_url)

    # ----- what can leave -----
    def _on_settings_changed(self, _old: Settings, new: Settings) -> None:
        self._show_remote_warning(new.ai.ollama_url)

    def _show_remote_warning(self, url: str) -> None:
        local = is_local_url(url)
        self.remote_warning.setVisible(not local)
        if not local:
            self.remote_warning.setText(self._ctx.t("privacy.remote_ollama", url=url))

    def _open_folder(self) -> None:
        url = QUrl.fromLocalFile(str(self._ctx.services.paths.data_dir))
        if not QDesktopServices.openUrl(url):
            _log.warning("Could not open the data folder")

    # ----- export -----
    def _ask_archive(self) -> Path | None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        start = str(Path(folder) / default_archive_name())
        chosen, _filter = QFileDialog.getSaveFileName(
            self, self._ctx.t("privacy.export_title"), start, self._ctx.t("privacy.zip_filter")
        )
        return Path(chosen) if chosen else None

    def start_export(self) -> None:
        target = self.choose_archive()
        if target is None:
            return
        services = self._ctx.services

        def run(task: TaskContext) -> ExportResult:
            return export_data(services.paths, target, services.database.snapshot, task)

        self.export_button.setEnabled(False)
        self._show_status(self._ctx.t("privacy.export_running"), "secondary")
        handle = services.tasks.submit(self._ctx.t("task.export"), run)
        self._export_task = handle.task_id
        self._export_target = target

    def _on_task_finished(self, event: TaskFinished) -> None:
        if event.task_id != self._export_task:
            return
        self._export_task = None
        self.export_button.setEnabled(True)
        if event.state is TaskState.SUCCEEDED and self._export_target is not None:
            target = self._export_target.with_suffix(".zip")
            self._show_status(self._ctx.t("privacy.export_done", path=str(target)), "success")
        elif event.state is TaskState.FAILED:
            message = (
                self._ctx.t(event.message_key, **dict(event.params))
                if event.message_key
                else self._ctx.t("error.export_failed")
            )
            self._show_status(message, "danger")
        else:
            self.export_status.hide()

    def _show_status(self, text: str, tone: str) -> None:
        self.export_status.setText(text)
        set_tone(self.export_status, tone)
        self.export_status.show()

    # ----- deletion -----
    def _ask_delete(self) -> bool:
        return DeleteConfirmation(self._ctx, self).exec() == QDialog.DialogCode.Accepted

    def request_deletion(self) -> bool:
        """After the typed confirmation, AeroStudy closes and deletes everything on its way
        out (nothing can be deleted while the database and the log are open)."""
        if not self.confirm_delete():
            return False
        self._ctx.settings.request_data_deletion()
        return True
