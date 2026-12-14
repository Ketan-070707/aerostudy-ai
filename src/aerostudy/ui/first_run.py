"""First-run assistant: language, theme, profile, Ollama and Tesseract detection, model choice.

Shown once, before the main window (docs/SPEC.md §8.1). Every step can be skipped: whatever
way it is closed, what was entered is saved and it is not shown again; everything stays
editable in Settings. Nothing is downloaded or installed from here: missing tools are only
explained.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import LANGUAGES, THEMES
from aerostudy.documents.tesseract import find_tesseract
from aerostudy.ui.components import (
    ai_badge_text,
    form_row,
    primary_button,
    secondary_button,
    set_tone,
)
from aerostudy.ui.screens.settings import MAX_TEXT

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

PAGES: Final = ("welcome", "profile", "tools", "done")


@dataclass
class Answers:
    """What was entered so far (kept when the language changes and the pages are rebuilt)."""

    language: str
    theme: str
    first_name: str = ""
    study_year: str = ""
    study_track: str = ""
    chat_model: str = ""


class FirstRunWizard(QDialog):
    def __init__(self, ctx: UiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        settings = ctx.settings.settings
        self.answers = Answers(
            settings.general.language,
            settings.appearance.theme,
            settings.general.first_name,
            settings.general.study_year,
            settings.general.study_track,
            settings.ai.chat_model,
        )
        self.tesseract: Path | None = find_tesseract()
        self.saved = False
        self.setObjectName("FirstRun")
        self.setModal(True)
        self.setMinimumSize(640, 520)
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(32, 28, 32, 24)
        self._content: QWidget | None = None
        self._page = 0
        ctx.ai.status_changed.connect(self._on_ai_status)
        self._build()

    # ----- building (again after a language change) -----
    def _build(self) -> None:
        t = self._ctx.t
        if self._content is not None:
            self._root.removeWidget(self._content)
            self._content.deleteLater()
        self._content = QWidget()
        column = QVBoxLayout(self._content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        self.setWindowTitle(t("first_run.window_title"))
        self.step_label = QLabel()
        self.step_label.setObjectName("Caption")
        self.title = QLabel()
        self.title.setObjectName("ScreenTitle")
        self.title.setWordWrap(True)
        self.pages = QStackedWidget()
        for builder in (self._welcome, self._profile, self._tools, self._done):
            self.pages.addWidget(builder())
        buttons = QHBoxLayout()
        self.later_button = secondary_button(t("first_run.later"), self.finish)
        self.back_button = secondary_button(t("first_run.back"), self.back)
        self.next_button: QPushButton = primary_button(t("first_run.next"), self.next)
        self.next_button.setDefault(True)
        buttons.addWidget(self.later_button)
        buttons.addStretch(1)
        buttons.addWidget(self.back_button)
        buttons.addWidget(self.next_button)
        column.addWidget(self.step_label)
        column.addWidget(self.title)
        column.addWidget(self.pages, 1)
        column.addLayout(buttons)
        self._root.addWidget(self._content)
        self._on_ai_status(self._ctx.ai.status)
        self.show_page(self._page)

    def _page_widget(self, intro_key: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        intro = QLabel(self._ctx.t(intro_key))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        return page, layout

    def _welcome(self) -> QWidget:
        t = self._ctx.t
        page, layout = self._page_widget("first_run.welcome_text")
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        self.language = QComboBox()
        for code in LANGUAGES:
            self.language.addItem(t(f"language.{code}"), code)
        self.language.setCurrentIndex(self.language.findData(self.answers.language))
        self.language.activated.connect(self._language_chosen)
        self.theme = QComboBox()
        for code in THEMES:
            self.theme.addItem(t(f"settings.theme.{code}"), code)
        self.theme.setCurrentIndex(self.theme.findData(self.answers.theme))
        self.theme.activated.connect(self._theme_chosen)
        form_row(form, t("settings.language"), self.language)
        form_row(form, t("settings.theme"), self.theme)
        layout.addLayout(form)
        layout.addStretch(1)
        return page

    def _profile(self) -> QWidget:
        t = self._ctx.t
        page, layout = self._page_widget("first_run.profile_text")
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        self.first_name = self._field(self.answers.first_name, t("settings.first_name_hint"))
        self.study_year = self._field(self.answers.study_year, t("settings.study_year_hint"))
        self.study_track = self._field(self.answers.study_track, t("settings.study_track_hint"))
        form_row(form, t("settings.first_name"), self.first_name)
        form_row(form, t("settings.study_year"), self.study_year)
        form_row(form, t("settings.study_track"), self.study_track)
        layout.addLayout(form)
        note = QLabel(t("settings.profile_note"))
        note.setObjectName("Caption")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        return page

    def _tools(self) -> QWidget:
        t = self._ctx.t
        page, layout = self._page_widget("first_run.tools_text")
        ollama_title = QLabel(t("first_run.ollama"))
        ollama_title.setObjectName("CardTitle")
        self.ollama_state = QLabel()
        self.ollama_state.setWordWrap(True)
        self.ollama_help = QLabel()
        self.ollama_help.setObjectName("Caption")
        self.ollama_help.setWordWrap(True)
        self.model = QComboBox()
        self.model.activated.connect(self._model_chosen)
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel(t("settings.chat_model")))
        model_row.addWidget(self.model, 1)
        self.check_button = secondary_button(t("settings.ai_check"), self._ctx.ai.refresh)
        model_row.addWidget(self.check_button)
        tesseract_title = QLabel(t("first_run.tesseract"))
        tesseract_title.setObjectName("CardTitle")
        self.tesseract_state = QLabel()
        self.tesseract_state.setWordWrap(True)
        self.tesseract_state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        tesseract_row = QHBoxLayout()
        tesseract_row.addWidget(self.tesseract_state, 1)
        tesseract_row.addWidget(secondary_button(t("settings.ai_check"), self.check_tesseract))
        for widget in (ollama_title, self.ollama_state, self.ollama_help):
            layout.addWidget(widget)
        layout.addLayout(model_row)
        layout.addSpacing(8)
        layout.addWidget(tesseract_title)
        layout.addLayout(tesseract_row)
        layout.addStretch(1)
        self._show_tesseract()
        return page

    def _done(self) -> QWidget:
        page, layout = self._page_widget("first_run.done_text")
        layout.addStretch(1)
        return page

    def _field(self, value: str, placeholder: str) -> QLineEdit:
        field = QLineEdit(value)
        field.setMaxLength(MAX_TEXT)
        field.setPlaceholderText(placeholder)
        return field

    # ----- navigation -----
    @property
    def page(self) -> str:
        return PAGES[self._page]

    def show_page(self, index: int) -> None:
        t = self._ctx.t
        self._page = index
        self.pages.setCurrentIndex(index)
        name = PAGES[index]
        self.step_label.setText(t("first_run.step", number=index + 1, total=len(PAGES)))
        self.title.setText(t(f"first_run.{name}_title"))
        self.back_button.setVisible(index > 0)
        self.later_button.setVisible(index < len(PAGES) - 1)
        last = index == len(PAGES) - 1
        self.next_button.setText(t("first_run.start") if last else t("first_run.next"))

    def next(self) -> None:
        self._collect()
        if self._page == len(PAGES) - 1:
            self.finish()
        else:
            self.show_page(self._page + 1)

    def back(self) -> None:
        self._collect()
        if self._page > 0:
            self.show_page(self._page - 1)

    def finish(self) -> None:
        """Save what was entered (even partly) and never show the assistant again."""
        self._collect()
        self._save()
        self.accept()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        self._collect()
        self._save()
        super().closeEvent(event)

    def reject(self) -> None:  # Esc: same as « Plus tard »
        self._collect()
        self._save()
        super().reject()

    # ----- answers -----
    def _collect(self) -> None:
        self.answers.first_name = self.first_name.text().strip()
        self.answers.study_year = self.study_year.text().strip()
        self.answers.study_track = self.study_track.text().strip()

    def _language_chosen(self, _index: int) -> None:
        code = str(self.language.currentData())
        if code == self.answers.language:
            return
        self._collect()
        self.answers.language = code
        # Nothing else is built yet, so the whole interface can switch now (no restart).
        self._ctx.services.translator.language = code
        self._build()

    def _theme_chosen(self, _index: int) -> None:
        self.answers.theme = str(self.theme.currentData())
        self._ctx.theme.apply(self.answers.theme)

    def _model_chosen(self, _index: int) -> None:
        self.answers.chat_model = str(self.model.currentData() or "")

    def _save(self) -> None:
        if self.saved:
            return
        controller = self._ctx.settings
        a = self.answers
        done = controller.update_section(
            "general",
            language=a.language,
            first_name=a.first_name,
            study_year=a.study_year,
            study_track=a.study_track,
            first_run_done=True,
        )
        done = controller.update_section("appearance", theme=a.theme) and done
        done = controller.update_section("ai", chat_model=a.chat_model) and done
        self.saved = done
        _log.info("First-run assistant closed (saved: %s)", done)

    # ----- tools -----
    def _on_ai_status(self, status: AiStatus) -> None:
        if not hasattr(self, "model"):
            return
        t = self._ctx.t
        url = self._ctx.settings.settings.ai.ollama_url
        text, tone, explanation = ai_badge_text(self._ctx.services.translator, status, url)
        self.ollama_state.setText(text)
        set_tone(self.ollama_state, tone)
        if status.state is AiState.UNAVAILABLE:
            help_text = t("first_run.ollama_missing")
        elif status.state in (AiState.ACTIVE, AiState.MODEL_MISSING, AiState.NO_MODEL) and (
            not status.models
        ):
            help_text = t("settings.models_none")
        elif status.models:
            help_text = t("first_run.choose_model")
        else:
            help_text = explanation
        self.ollama_help.setText(help_text)
        self.model.clear()
        self.model.addItem(t("settings.model_none"), "")
        for name in status.models:
            self.model.addItem(name, name)
        if self.answers.chat_model and self.answers.chat_model not in status.models:
            self.answers.chat_model = ""  # only an installed model can be chosen here
        self.model.setCurrentIndex(max(self.model.findData(self.answers.chat_model), 0))
        self.model.setEnabled(bool(status.models))

    def check_tesseract(self) -> None:
        self.tesseract = find_tesseract()
        self._show_tesseract()

    def _show_tesseract(self) -> None:
        t = self._ctx.t
        if self.tesseract is not None:
            self.tesseract_state.setText(t("first_run.tesseract_found", path=str(self.tesseract)))
            set_tone(self.tesseract_state, "success")
        else:
            self.tesseract_state.setText(t("first_run.tesseract_missing"))
            set_tone(self.tesseract_state, "secondary")
