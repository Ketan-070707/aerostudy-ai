"""Student overview with local study, grade and training evidence."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QDate, QDateTime, QLocale, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import Settings
from aerostudy.flashcards.service import Flashcards
from aerostudy.ui.components import (
    Card,
    ai_badge_text,
    plain_tip,
    secondary_button,
    set_tone,
)
from aerostudy.ui.screens.dashboard import Dashboard
from aerostudy.ui.screens.training import Training

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

LOCALES = {"fr": QLocale(QLocale.Language.French, QLocale.Country.France)}


def long_date(language: str, date: QDate) -> str:
    locale = LOCALES.get(language, QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom))
    text = locale.toString(date, "dddd d MMMM")
    return text[:1].upper() + text[1:]


class OverviewScreen(QWidget):
    open_flashcards = Signal()
    open_settings = Signal(str)  # section to show
    open_palette = Signal()
    open_document = Signal(int)  # document id, shown in the library
    open_library = Signal()

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        services = Card(ctx.t("overview.services"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        self.ai_value = QLabel()
        self.database_value = QLabel()
        self.data_dir_value = QLabel(str(ctx.services.paths.data_dir))
        self.data_dir_value.setObjectName("Secondary")
        for row, (key, value) in enumerate(
            (
                ("overview.service.ai", self.ai_value),
                ("overview.service.database", self.database_value),
                ("overview.service.data_dir", self.data_dir_value),
            )
        ):
            label = QLabel(ctx.t(key))
            label.setObjectName("Secondary")
            grid.addWidget(label, row, 0)
            value.setWordWrap(True)
            grid.addWidget(value, row, 1)
        services.body.addLayout(grid)

        scope = Card(ctx.t("overview.scope.title"))
        scope_text = QLabel(ctx.t("overview.scope.text"))
        scope_text.setWordWrap(True)
        scope_text.setObjectName("Secondary")
        scope.body.addWidget(scope_text)
        self.flash_due = secondary_button("", self.open_flashcards.emit)

        self.due_timer = QTimer(self)
        self.due_timer.timeout.connect(self.refresh_due)
        self.due_timer.start(30000)

        actions = Card(ctx.t("overview.actions.title"))
        self.action_row = QHBoxLayout()
        self.action_row.setSpacing(8)
        self.profile_action = secondary_button(
            ctx.t("overview.actions.profile"), lambda: self.open_settings.emit("general")
        )
        self.model_action = secondary_button(
            ctx.t("overview.actions.model"), lambda: self.open_settings.emit("ai")
        )
        self.backups_action = secondary_button(
            ctx.t("overview.actions.backups"), lambda: self.open_settings.emit("data")
        )
        self.palette_action = secondary_button("", self.open_palette.emit)
        self.action_buttons: list[QPushButton] = [
            self.profile_action,
            self.model_action,
            self.backups_action,
            self.palette_action,
        ]
        for button in self.action_buttons:
            self.action_row.addWidget(button)
        self.action_row.addStretch(1)
        actions.body.addLayout(self.action_row)

        self.recent = Card(ctx.t("overview.recent.title"))
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(4)
        self.recent.body.addLayout(self.recent_list)
        self.recent_empty = QLabel(ctx.t("overview.recent.empty"))
        self.recent_empty.setObjectName("Secondary")
        self.recent_empty.setWordWrap(True)
        self.recent_library = secondary_button(
            ctx.t("overview.recent.open_library"), self.open_library.emit
        )
        self.recent.body.addWidget(self.recent_empty)
        self.recent.body.addWidget(self.recent_library, 0, Qt.AlignmentFlag.AlignLeft)
        self.recent_buttons: list[QPushButton] = []

        self.training = Training(ctx)
        self.dashboard = Dashboard(ctx, self.training)
        self.dashboard.due.body.addWidget(self.flash_due)
        layout.addWidget(self.dashboard)
        layout.addWidget(self.training)
        layout.addWidget(self.recent)
        layout.addWidget(services)
        layout.addWidget(actions)
        layout.addWidget(scope)
        layout.addStretch(1)

        self._ai_status = ctx.ai.status
        self.refresh_database()
        self.refresh_recent()
        self.show_ai_status(ctx.ai.status)
        ctx.ai.status_changed.connect(self.show_ai_status)
        ctx.settings.changed.connect(self._on_settings_changed)
        ctx.settings.shortcuts_changed.connect(self._refresh_actions)
        # The start-up backup runs in the background: show it as soon as it is done.
        ctx.events.task_finished.connect(self._on_task_finished)

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self.training.refresh()
        self.refresh_due()

    def refresh_due(self) -> None:
        if self.isVisible():
            self.dashboard.refresh()
            count = Flashcards(self._ctx.services.database.db).stats(datetime.now(UTC)).due
            self.flash_due.setText(self._ctx.t("flash.due", count=count))

    def header_texts(self) -> tuple[str, str]:
        general = self._ctx.services.config.settings.general
        title = (
            self._ctx.t("overview.greeting", name=general.first_name)
            if general.first_name
            else self._ctx.t("overview.greeting_anonymous")
        )
        date = long_date(self._ctx.services.translator.language, QDate.currentDate())
        return title, self._ctx.t("overview.subtitle", date=date)

    def show_ai_status(self, status: AiStatus) -> None:
        self._ai_status = status
        url = self._ctx.services.config.settings.ai.ollama_url
        text, tone, tip = ai_badge_text(self._ctx.services.translator, status, url)
        self.ai_value.setText(f"{text}\n{tip}")
        set_tone(self.ai_value, tone if tone != "neutral" else "secondary")
        self._refresh_actions()

    def _on_settings_changed(self, _old: Settings, _new: Settings) -> None:
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        """Only what is useful now: no profile yet, or models installed but none chosen."""
        settings = self._ctx.services.config.settings
        status = self._ai_status
        palette = self._ctx.services.shortcuts.sequence("palette")
        self.palette_action.setText(
            self._ctx.t("overview.actions.palette", shortcut=palette)
            if palette
            else self._ctx.t("overview.actions.palette_plain")
        )
        self.profile_action.setVisible(not settings.general.first_name)
        self.model_action.setVisible(
            status.state is not AiState.UNAVAILABLE
            and bool(status.models)
            and not settings.ai.chat_model
        )

    def _on_task_finished(self, _event: object) -> None:
        self.refresh_database()
        self.refresh_recent()
        if self.isVisible():
            self.training.refresh()

    def refresh_recent(self) -> None:
        """The last imported documents (real ones only; an invitation when there is none)."""
        for button in self.recent_buttons:
            self.recent_list.removeWidget(button)
            button.deleteLater()
        self.recent_buttons = []
        documents = self._ctx.services.library.recent(5)
        for document in documents:
            label = document.title
            if document.subject:
                label += f" — {document.subject}"
            button = QPushButton(label)
            button.setObjectName("RecentDocument")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(plain_tip(document.original_name))
            button.clicked.connect(partial(self.open_document.emit, document.id))
            self.recent_list.addWidget(button)
            self.recent_buttons.append(button)
        self.recent_empty.setVisible(not documents)
        self.recent_library.setVisible(not documents)

    def refresh_database(self) -> None:
        latest = self._ctx.services.database.backups.latest()
        if latest is None:
            text = self._ctx.t("overview.database.no_backup")
        else:
            language = self._ctx.services.translator.language
            locale = LOCALES.get(language, QLocale(QLocale.Language.English))
            c = latest.created_at
            moment = QDateTime(QDate(c.year, c.month, c.day), QTime(c.hour, c.minute))
            when = locale.toString(moment, QLocale.FormatType.ShortFormat)
            text = self._ctx.t("overview.database.last_backup", date=when)
        self.database_value.setText(text)
