"""Overview (minimal, phase 1): greeting, date, real state of the services, current scope.

No figure is displayed until real data exists (golden rule 1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QDate, QDateTime, QLocale, QTime
from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from aerostudy.ai.status import AiStatus
from aerostudy.ui.components import Card, ai_badge_text, set_tone

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

LOCALES = {"fr": QLocale(QLocale.Language.French, QLocale.Country.France)}


def long_date(language: str, date: QDate) -> str:
    locale = LOCALES.get(language, QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom))
    text = locale.toString(date, "dddd d MMMM")
    return text[:1].upper() + text[1:]


class OverviewScreen(QWidget):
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

        layout.addWidget(services)
        layout.addWidget(scope)
        layout.addStretch(1)

        self.refresh_database()
        self.show_ai_status(ctx.ai.status)
        ctx.ai.status_changed.connect(self.show_ai_status)
        # The start-up backup runs in the background: show it as soon as it is done.
        ctx.events.task_finished.connect(self._on_task_finished)

    def header_texts(self) -> tuple[str, str]:
        general = self._ctx.services.config.settings.general
        title = (
            self._ctx.t("overview.greeting", name=general.first_name)
            if general.first_name
            else self._ctx.t("overview.greeting_anonymous")
        )
        date = long_date(general.language, QDate.currentDate())
        return title, self._ctx.t("overview.subtitle", date=date)

    def show_ai_status(self, status: AiStatus) -> None:
        url = self._ctx.services.config.settings.ai.ollama_url
        text, tone, tip = ai_badge_text(self._ctx.services.translator, status, url)
        self.ai_value.setText(f"{text}\n{tip}")
        set_tone(self.ai_value, tone if tone != "neutral" else "secondary")

    def _on_task_finished(self, _event: object) -> None:
        self.refresh_database()

    def refresh_database(self) -> None:
        latest = self._ctx.services.database.backups.latest()
        if latest is None:
            text = self._ctx.t("overview.database.no_backup")
        else:
            language = self._ctx.services.config.settings.general.language
            locale = LOCALES.get(language, QLocale(QLocale.Language.English))
            c = latest.created_at
            moment = QDateTime(QDate(c.year, c.month, c.day), QTime(c.hour, c.minute))
            when = locale.toString(moment, QLocale.FormatType.ShortFormat)
            text = self._ctx.t("overview.database.last_backup", date=when)
        self.database_value.setText(text)
