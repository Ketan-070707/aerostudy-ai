"""Reusable building blocks. Colours come from the style sheet (``ui.theme``) through object
names and the ``tone`` property, never from the widgets themselves.

- :class:`Card`: bordered panel with an optional title (``#Card``, ``#CardTitle``).
- :class:`StatusBadge`: small pill whose ``tone`` is ``success``, ``warning``, ``danger`` or
  ``neutral``.
- :class:`ScreenHeader`: screen title, subtitle and the AI status badge on the right.
- :func:`set_tone`: change the tone of a label or badge and refresh its style.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.i18n import Translator

TONES: Final = ("success", "warning", "danger", "neutral", "secondary")

AI_TONES: Final = {
    AiState.CHECKING: "neutral",
    AiState.ACTIVE: "success",
    AiState.NO_MODEL: "warning",
    AiState.MODEL_MISSING: "warning",
    AiState.UNAVAILABLE: "danger",
}


def set_tone(widget: QWidget, tone: str) -> None:
    if tone not in TONES:
        raise ValueError(f"unknown tone {tone!r}")
    widget.setProperty("tone", tone)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)


class Card(QWidget):
    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 16, 16, 16)
        self.body.setSpacing(8)
        self.title_label: QLabel | None = None
        if title:
            self.title_label = QLabel(title)
            self.title_label.setObjectName("CardTitle")
            self.body.addWidget(self.title_label)


class StatusBadge(QLabel):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusBadge")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        set_tone(self, "neutral")


def ai_badge_text(tr: Translator, status: AiStatus, url: str) -> tuple[str, str, str]:
    """Badge text, tone and tooltip for an AI status."""
    state = status.state
    text = tr.t(f"ai.badge.{state.value}")
    if state is AiState.ACTIVE:
        tip = tr.t("ai.tooltip.active", count=len(status.models))
    elif state is AiState.MODEL_MISSING:
        tip = tr.t("ai.tooltip.model_missing", model=status.model)
    elif state is AiState.UNAVAILABLE:
        tip = tr.t("ai.tooltip.unavailable", url=url)
    else:
        tip = tr.t(f"ai.tooltip.{state.value}")
    return text, AI_TONES[state], tip


class ScreenHeader(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.title = QLabel()
        self.title.setObjectName("ScreenTitle")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("ScreenSubtitle")
        texts.addWidget(self.title)
        texts.addWidget(self.subtitle)
        layout.addLayout(texts, 1)
        self.badge = StatusBadge()
        layout.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)

    def set_texts(self, title: str, subtitle: str) -> None:
        self.title.setText(title)
        self.subtitle.setText(subtitle)
        self.subtitle.setVisible(bool(subtitle))

    def set_ai_status(self, text: str, tone: str, tooltip: str) -> None:
        self.badge.setText(text)
        self.badge.setToolTip(tooltip)
        self.badge.setAccessibleName(text)
        set_tone(self.badge, tone)
