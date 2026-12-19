"""Settings screen: general, appearance, local AI, privacy, data and backups, shortcuts.

Every change is saved at once through :class:`SettingsController`. Sections backed by the
settings file can be reset to their defaults, after confirmation (docs/SPEC.md §7.1, §8.1).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QDateTime, QLocale, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import LANGUAGES, THEMES, Settings
from aerostudy.core.errors import AeroStudyError
from aerostudy.core.shortcuts import ACTIONS
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskState
from aerostudy.database.backups import BackupInfo
from aerostudy.security.credentials import Credentials
from aerostudy.ui.api_keys import ApiKeys
from aerostudy.ui.components import Card, form_row, secondary_button, set_tone
from aerostudy.ui.expenses import Expenses
from aerostudy.ui.model_panel import ModelPanel
from aerostudy.ui.noor import NoorPanel
from aerostudy.ui.screens.diagnostics import DiagnosticsPanel
from aerostudy.ui.screens.privacy import PrivacyPanel

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

SECTIONS: Final = ("general", "appearance", "ai", "privacy", "data", "shortcuts", "diagnostics")
RESETTABLE: Final = frozenset({"general", "appearance", "ai", "data"})
MAX_TEXT: Final = 60  # same limit as the settings file (core.config)


def _form() -> QFormLayout:
    form = QFormLayout()
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setHorizontalSpacing(24)
    form.setVerticalSpacing(12)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    return form


def _left(*widgets: QWidget) -> QHBoxLayout:
    """Buttons kept at their natural width inside a form."""
    row = QHBoxLayout()
    row.setSpacing(8)
    for widget in widgets:
        row.addWidget(widget)
    row.addStretch(1)
    return row


def _caption(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName("Caption")
    label.setWordWrap(True)
    return label


def backup_datetime(info: BackupInfo) -> QDateTime:
    created = info.created_at
    return QDateTime.fromString(created.strftime("%Y-%m-%d %H:%M:%S"), "yyyy-MM-dd HH:mm:ss")


class SettingsScreen(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._loading = False
        self._backup_task: int | None = None
        self._restore_task: int | None = None
        # Asks a yes/no question; tests replace it to answer without a dialog.
        self.confirm: Callable[[str, str], bool] = self._ask

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        self.nav = QListWidget()
        self.nav.setObjectName("SettingsNav")
        self.nav.setFixedWidth(220)
        self.nav.setAccessibleName(ctx.t("screen.settings"))
        for section in SECTIONS:
            item = QListWidgetItem(ctx.t(f"settings.{section}"))
            item.setData(Qt.ItemDataRole.UserRole, section)
            self.nav.addItem(item)
        # Height follows the styled rows (padding comes from the theme).
        self.nav.setSizeAdjustPolicy(QListWidget.SizeAdjustPolicy.AdjustToContents)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pages = QStackedWidget()
        row.addWidget(self.nav, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.pages, 1)

        self.cards: dict[str, Card] = {}
        self.reset_buttons: dict[str, QPushButton] = {}
        builders: dict[str, Callable[[Card], None]] = {
            "general": self._build_general,
            "appearance": self._build_appearance,
            "ai": self._build_ai,
            "privacy": self._build_privacy,
            "data": self._build_data,
            "shortcuts": self._build_shortcuts,
            "diagnostics": self._build_diagnostics,
        }
        for section in SECTIONS:
            card = Card(ctx.t(f"settings.{section}"))
            builders[section](card)
            if section in RESETTABLE:
                card.body.addSpacing(8)
                button = secondary_button(ctx.t("settings.reset"), self._reset_handler(section))
                self.reset_buttons[section] = button
                card.body.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            self.cards[section] = card
            holder = QWidget()
            column = QVBoxLayout(holder)
            column.setContentsMargins(0, 0, 8, 0)
            column.addWidget(card)
            column.addStretch(1)
            scroll = QScrollArea()
            scroll.setObjectName("SettingsScroll")
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setWidget(holder)
            self.pages.addWidget(scroll)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)

        ctx.settings.changed.connect(self._on_settings_changed)
        ctx.settings.failed.connect(self._show_error)
        ctx.ai.status_changed.connect(self._fill_models)
        ctx.events.task_finished.connect(self._on_task_finished)
        self._load(ctx.settings.settings)

    # ----- public -----
    def header_texts(self) -> tuple[str, str]:
        return self._ctx.t("screen.settings"), self._ctx.t("settings.subtitle")

    @property
    def current_section(self) -> str:
        return SECTIONS[self.nav.currentRow()]

    def open_section(self, section: str) -> None:
        self.nav.setCurrentRow(SECTIONS.index(section))

    def reset_section(self, section: str) -> bool:
        """Back to the defaults of one section, after confirmation."""
        t = self._ctx.t
        if not self.confirm(
            t("settings.reset_title", section=t(f"settings.{section}")),
            t("settings.reset_text"),
        ):
            return False
        if section == "shortcuts":
            try:
                self._ctx.services.shortcuts.reset()
            except AeroStudyError as error:
                self._show_error(self._ctx.services.translator.error_message(error))
                return False
            self.shortcut_error.hide()
            self._load_shortcuts()
            self._ctx.settings.shortcuts_changed.emit()
            return True
        return self._ctx.settings.reset_section(section)

    # ----- building -----
    def _reset_handler(self, section: str) -> Callable[[], object]:
        return lambda: self.reset_section(section)

    def _build_general(self, card: Card) -> None:
        t = self._ctx.t
        form = _form()
        self.language = QComboBox()
        for code in LANGUAGES:
            self.language.addItem(t(f"language.{code}"), code)
        self.language.activated.connect(self._save_language)
        self.restart_note = _caption(t("settings.language_restart"))
        set_tone(self.restart_note, "warning")
        self.first_name = self._text_field("general", "first_name", t("settings.first_name_hint"))
        self.study_year = self._text_field("general", "study_year", t("settings.study_year_hint"))
        self.study_track = self._text_field(
            "general", "study_track", t("settings.study_track_hint")
        )
        form_row(form, t("settings.language"), self.language)
        form.addRow("", self.restart_note)
        form_row(form, t("settings.first_name"), self.first_name)
        form_row(form, t("settings.study_year"), self.study_year)
        form_row(form, t("settings.study_track"), self.study_track)
        card.body.addLayout(form)
        card.body.addWidget(_caption(t("settings.profile_note")))

    def _build_appearance(self, card: Card) -> None:
        t = self._ctx.t
        form = _form()
        self.theme = QComboBox()
        for code in THEMES:
            self.theme.addItem(t(f"settings.theme.{code}"), code)
        self.theme.activated.connect(self._save_theme)
        self.reduce_animations = QCheckBox(t("settings.reduce_animations"))
        self.reduce_animations.toggled.connect(self._save_reduce_animations)
        form_row(form, t("settings.theme"), self.theme)
        form.addRow("", self.reduce_animations)
        card.body.addLayout(form)

    def _build_ai(self, card: Card) -> None:
        t = self._ctx.t
        form = _form()
        self.ollama_url = QLineEdit()
        self.ollama_url.setMaxLength(200)
        self.ollama_url.editingFinished.connect(self._save_url)
        self.chat_model = QComboBox()
        self.chat_model.activated.connect(self._save_chat_model)
        self.embedding_model = QComboBox()
        self.embedding_model.activated.connect(self._save_embedding_model)
        self.models_note = _caption()
        self.check_button = secondary_button(t("settings.ai_check"), self._ctx.ai.refresh)
        self.num_thread = QSpinBox()
        self.num_thread.setRange(1, 64)
        self.num_thread.editingFinished.connect(
            lambda: self._save("ai", num_thread=self.num_thread.value())
        )
        self.num_ctx = QSpinBox()
        self.num_ctx.setRange(512, 131072)
        self.num_ctx.setSingleStep(1024)
        self.num_ctx.editingFinished.connect(lambda: self._save("ai", num_ctx=self.num_ctx.value()))
        self.think = QCheckBox(t("settings.think"))
        self.think.toggled.connect(self._save_think)
        form_row(form, t("settings.ollama_url"), self.ollama_url)
        form_row(form, t("settings.chat_model"), self.chat_model)
        form_row(form, t("settings.embedding_model"), self.embedding_model)
        form.addRow("", self.models_note)
        form.addRow("", _left(self.check_button))
        form_row(form, t("settings.num_thread"), self.num_thread)
        form_row(form, t("settings.num_ctx"), self.num_ctx)
        form.addRow("", self.think)
        card.body.addLayout(form)
        card.body.addWidget(_caption(t("settings.ai_note")))
        card.body.addSpacing(12)
        self.model_panel = ModelPanel(self._ctx)
        card.body.addWidget(self.model_panel)
        self.api_keys = secondary_button(t("online.title"), self.manage_keys)
        self.expenses = secondary_button(t("online.expenses"), self.manage_expenses)
        card.body.addLayout(_left(self.api_keys, self.expenses))

    def manage_expenses(self) -> None:
        dialog = Expenses(self, self._ctx)
        dialog.exec()
        dialog.deleteLater()

    def manage_keys(self) -> None:
        dialog = ApiKeys(self, self._ctx, Credentials(), self.confirm)
        dialog.exec()
        dialog.deleteLater()

    def _build_privacy(self, card: Card) -> None:
        self.noor = NoorPanel(self._ctx)
        card.body.addWidget(self.noor)
        self.privacy = PrivacyPanel(self._ctx)
        card.body.addWidget(self.privacy)

    def _build_diagnostics(self, card: Card) -> None:
        self.diagnostics = DiagnosticsPanel(self._ctx)
        card.body.addWidget(self.diagnostics)

    def _build_data(self, card: Card) -> None:
        t = self._ctx.t
        form = _form()
        folder = QLabel(str(self._ctx.services.paths.data_dir))
        folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        folder.setWordWrap(True)
        self.open_folder_button = secondary_button(
            t("settings.open_folder"), self._open_data_folder
        )
        self.backup_interval = QSpinBox()
        self.backup_interval.setRange(1, 720)
        self.backup_interval.setSuffix(t("settings.hours_suffix"))
        self.backup_interval.editingFinished.connect(
            lambda: self._save("data", backup_interval_hours=self.backup_interval.value())
        )
        self.backups_to_keep = QSpinBox()
        self.backups_to_keep.setRange(1, 100)
        self.backups_to_keep.editingFinished.connect(
            lambda: self._save("data", backups_to_keep=self.backups_to_keep.value())
        )
        self.import_max = QSpinBox()
        self.import_max.setRange(1, 2048)
        self.import_max.setSuffix(t("settings.mb_suffix"))
        self.import_max.setToolTip(t("settings.import_max_tip"))
        self.import_max.editingFinished.connect(
            lambda: self._save("data", import_max_mb=self.import_max.value())
        )
        form_row(form, t("settings.data_folder"), folder)
        form.addRow("", _left(self.open_folder_button))
        form_row(form, t("settings.backup_interval"), self.backup_interval)
        form_row(form, t("settings.backups_to_keep"), self.backups_to_keep)
        form_row(form, t("settings.import_max"), self.import_max)
        card.body.addLayout(form)
        card.body.addSpacing(12)
        title = QLabel(t("settings.backups"))
        title.setObjectName("CardTitle")
        card.body.addWidget(title)
        self.backup_list = QListWidget()
        self.backup_list.setObjectName("BackupList")
        self.backup_list.setMinimumHeight(180)
        self.backup_list.currentRowChanged.connect(self._on_backup_row)
        self.backup_empty = _caption(t("settings.no_backup"))
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.backup_button = secondary_button(t("settings.backup_now"), self.start_backup)
        self.restore_button = secondary_button(t("settings.restore"), self.restore_selected)
        buttons.addWidget(self.backup_button)
        buttons.addWidget(self.restore_button)
        buttons.addStretch(1)
        self.backup_status = _caption()
        self.backup_status.hide()
        card.body.addWidget(self.backup_list)
        card.body.addWidget(self.backup_empty)
        card.body.addLayout(buttons)
        card.body.addWidget(self.backup_status)
        card.body.addWidget(_caption(t("settings.restore_note")))
        self.refresh_backups()

    def _build_shortcuts(self, card: Card) -> None:
        t = self._ctx.t
        form = _form()
        self.shortcut_edits: dict[str, QKeySequenceEdit] = {}
        bound = self._ctx.settings.bound_actions
        for action in ACTIONS:
            if action.action_id.startswith("screen_") and action.action_id not in bound:
                continue  # no such screen yet: nothing to show (conflicts are still checked)
            label = (
                t("shortcut.screen", number=action.action_id.removeprefix("screen_"))
                if action.action_id.startswith("screen_")
                else t(action.label_key)
            )
            edit = QKeySequenceEdit()
            edit.setMaximumSequenceLength(1)
            edit.setClearButtonEnabled(True)
            edit.setAccessibleName(label)
            if action.action_id not in bound:
                edit.setEnabled(False)
                label = t("settings.shortcut_reserved", action=label)
            edit.editingFinished.connect(self._shortcut_handler(action.action_id))
            self.shortcut_edits[action.action_id] = edit
            form_row(form, label, edit)
        card.body.addLayout(form)
        self.shortcut_error = QLabel()
        self.shortcut_error.setWordWrap(True)
        set_tone(self.shortcut_error, "danger")
        self.shortcut_error.hide()
        card.body.addWidget(self.shortcut_error)
        card.body.addWidget(_caption(t("settings.shortcuts_note")))
        card.body.addSpacing(8)
        button = secondary_button(t("settings.reset"), self._reset_handler("shortcuts"))
        self.reset_buttons["shortcuts"] = button
        card.body.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

    def _text_field(self, section: str, name: str, placeholder: str) -> QLineEdit:
        field = QLineEdit()
        field.setMaxLength(MAX_TEXT)
        field.setPlaceholderText(placeholder)
        field.editingFinished.connect(lambda: self._save(section, **{name: field.text().strip()}))
        return field

    def _shortcut_handler(self, action_id: str) -> Callable[[], object]:
        return lambda: self.save_shortcut(action_id)

    # ----- loading and saving -----
    def _load(self, settings: Settings) -> None:
        self._loading = True
        try:
            general, appearance, ai, data = (
                settings.general,
                settings.appearance,
                settings.ai,
                settings.data,
            )
            self.language.setCurrentIndex(self.language.findData(general.language))
            self.first_name.setText(general.first_name)
            self.study_year.setText(general.study_year)
            self.study_track.setText(general.study_track)
            self.theme.setCurrentIndex(self.theme.findData(appearance.theme))
            self.reduce_animations.setChecked(appearance.reduce_animations)
            self.ollama_url.setText(ai.ollama_url)
            self.num_thread.setValue(ai.num_thread)
            self.num_ctx.setValue(ai.num_ctx)
            self.think.setChecked(ai.think)
            self.backup_interval.setValue(data.backup_interval_hours)
            self.backups_to_keep.setValue(data.backups_to_keep)
            self.import_max.setValue(data.import_max_mb)
            self._fill_models(self._ctx.ai.status)
            self._load_shortcuts()
            self.restart_note.setVisible(self._ctx.settings.restart_needed)
        finally:
            self._loading = False

    def _load_shortcuts(self) -> None:
        registry = self._ctx.services.shortcuts
        for action_id, edit in self.shortcut_edits.items():
            edit.blockSignals(True)
            edit.setKeySequence(QKeySequence(registry.sequence(action_id)))
            edit.blockSignals(False)

    def _save(self, section: str, **values: object) -> None:
        if not self._loading:
            self._ctx.settings.update_section(section, **values)

    def _save_theme(self, _index: int) -> None:
        self._save("appearance", theme=str(self.theme.currentData()))

    def _save_reduce_animations(self, on: bool) -> None:
        self._save("appearance", reduce_animations=on)

    def _save_chat_model(self, _index: int) -> None:
        self._save("ai", chat_model=str(self.chat_model.currentData() or ""))

    def _save_embedding_model(self, _index: int) -> None:
        self._save("ai", embedding_model=str(self.embedding_model.currentData() or ""))

    def _save_think(self, on: bool) -> None:
        self._save("ai", think=on)

    def _on_backup_row(self, row: int) -> None:
        self.restore_button.setEnabled(row >= 0 and self._restore_task is None)

    def _save_language(self, _index: int) -> None:
        self._save("general", language=str(self.language.currentData()))
        self.restart_note.setVisible(self._ctx.settings.restart_needed)

    def _save_url(self) -> None:
        url = self.ollama_url.text().strip()
        if not url.startswith(("http://", "https://")):
            self.ollama_url.setText(self._ctx.settings.settings.ai.ollama_url)
            self._show_error(self._ctx.t("settings.url_invalid"))
            return
        self._save("ai", ollama_url=url)

    def save_shortcut(self, action_id: str) -> bool:
        edit = self.shortcut_edits[action_id]
        text = edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        registry = self._ctx.services.shortcuts
        if text == registry.sequence(action_id):
            return True
        try:
            registry.set(action_id, text)
        except AeroStudyError as error:
            self.shortcut_error.setText(self._ctx.services.translator.error_message(error))
            self.shortcut_error.show()
            self._load_shortcuts()
            return False
        self.shortcut_error.hide()
        self._load_shortcuts()
        self._ctx.settings.shortcuts_changed.emit()
        return True

    def _fill_models(self, status: AiStatus) -> None:
        ai = self._ctx.settings.settings.ai
        t = self._ctx.t
        models = status.models
        combos = ((self.chat_model, ai.chat_model), (self.embedding_model, ai.embedding_model))
        for combo, current in combos:
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(t("settings.model_none"), "")
            for name in models:
                combo.addItem(name, name)
            if current and current not in models:
                combo.addItem(t("settings.model_missing", model=current), current)
            combo.setCurrentIndex(max(combo.findData(current), 0))
            combo.setEnabled(bool(models) or bool(current))
            combo.blockSignals(False)
        if status.state is AiState.CHECKING:
            note = t("ai.badge.checking")
        elif status.state is AiState.UNAVAILABLE:
            note = t("settings.models_unavailable")
        elif not models:
            note = t("settings.models_none")
        else:
            note = t("settings.models_found", count=len(models))
        self.models_note.setText(note)

    def _on_settings_changed(self, _old: Settings, new: Settings) -> None:
        self._load(new)

    def _show_error(self, text: str) -> None:
        QMessageBox.warning(self, self._ctx.t("settings.error_title"), text)

    def _ask(self, title: str, text: str) -> bool:
        answer = QMessageBox.question(self, title, text)
        return answer == QMessageBox.StandardButton.Yes

    # ----- data folder and backups -----
    def _open_data_folder(self) -> None:
        url = QUrl.fromLocalFile(str(self._ctx.services.paths.data_dir))
        if not QDesktopServices.openUrl(url):
            _log.warning("Could not open the data folder")

    def refresh_backups(self) -> None:
        self.backup_list.clear()
        english = self._ctx.services.translator.language == "en"
        locale = QLocale(QLocale.Language.English if english else QLocale.Language.French)
        for info in self._ctx.services.database.backups.list():
            when = locale.toString(backup_datetime(info), QLocale.FormatType.ShortFormat)
            reason = self._ctx.t(f"backup.reason.{info.reason}")
            try:
                size = self._ctx.t("settings.size_kb", size=max(1, round(info.size_bytes / 1024)))
            except OSError:  # removed meanwhile: list it without a size
                size = "?"
            item = QListWidgetItem(f"{when}  ·  {reason}  ·  {size}")
            item.setData(Qt.ItemDataRole.UserRole, str(info.path))
            self.backup_list.addItem(item)
        has_backups = self.backup_list.count() > 0
        self.backup_list.setVisible(has_backups)
        self.backup_empty.setVisible(not has_backups)
        self.restore_button.setEnabled(False)

    def start_backup(self) -> None:
        database = self._ctx.services.database

        def run(_task: TaskContext) -> BackupInfo:
            return database.backups.create("manual")

        self.backup_button.setEnabled(False)
        self._set_backup_status(self._ctx.t("settings.backup_running"), "secondary")
        handle = self._ctx.services.tasks.submit(self._ctx.t("task.backup_manual"), run)
        self._backup_task = handle.task_id

    def restore_selected(self) -> None:
        if self.backup_list.currentRow() < 0:
            return
        item = self.backup_list.currentItem()
        path = Path(str(item.data(Qt.ItemDataRole.UserRole)))
        t = self._ctx.t
        if not self.confirm(t("settings.restore_title"), t("settings.restore_text")):
            return
        database = self._ctx.services.database

        def run(_task: TaskContext) -> None:
            database.restore(path)

        self.restore_button.setEnabled(False)
        self.backup_button.setEnabled(False)
        self._set_backup_status(t("settings.restore_running"), "secondary")
        handle = self._ctx.services.tasks.submit(t("task.restore"), run)
        self._restore_task = handle.task_id

    def _on_task_finished(self, event: TaskFinished) -> None:
        if event.task_id not in (self._backup_task, self._restore_task):
            return
        restore = event.task_id == self._restore_task
        self._backup_task = self._restore_task = None
        self.backup_button.setEnabled(True)
        self.refresh_backups()
        if event.state is TaskState.SUCCEEDED:
            key = "settings.restore_done" if restore else "settings.backup_done"
            self._set_backup_status(self._ctx.t(key), "success")
        elif event.state is TaskState.FAILED:
            # The notification centre also reports it, with the translated reason.
            self._set_backup_status(self._ctx.t("settings.backup_failed"), "danger")
        else:
            self.backup_status.hide()

    def _set_backup_status(self, text: str, tone: str) -> None:
        self.backup_status.setText(text)
        set_tone(self.backup_status, tone)
        self.backup_status.show()
