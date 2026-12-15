"""Reusable building blocks. Colours come from the style sheet (``ui.theme``) through object
names and the ``tone`` property, never from the widgets themselves.

- :class:`Card`: bordered panel with an optional title (``#Card``, ``#CardTitle``).
- :class:`StatusBadge`: small pill whose ``tone`` is ``success``, ``warning``, ``danger`` or
  ``neutral``.
- :class:`ScreenHeader`: screen title, subtitle and the AI status badge on the right.
- :class:`KpiCard`: key figure (label, value, caption). Only for real values.
- :class:`ProgressBar`: thin bar whose ``tone`` follows the level.
- :func:`primary_button`, :func:`secondary_button`, :func:`text_field`.
- :class:`EmptyState`: icon, title, explanation and an optional real action.
- :func:`attach_context_menu`: right-click menu built from (label, callback) pairs.
- :func:`set_tone`: change the tone of a label or badge and refresh its style.

The developer gallery (``ui/gallery.py``) shows each of them in both themes.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Sequence
from typing import Final

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.i18n import Translator
from aerostudy.ui.theme import Tokens, make_icon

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
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop)  # content stays at the top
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
        self._trailing = QHBoxLayout()
        self._trailing.setSpacing(8)
        self.badge = StatusBadge()
        self._trailing.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(self._trailing)
        layout.setAlignment(self._trailing, Qt.AlignmentFlag.AlignTop)

    def add_trailing(self, widget: QWidget) -> None:
        """Add a control at the right of the badge (e.g. the notification bell)."""
        self._trailing.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_texts(self, title: str, subtitle: str) -> None:
        self.title.setText(title)
        self.subtitle.setText(subtitle)
        self.subtitle.setVisible(bool(subtitle))

    def set_ai_status(self, text: str, tone: str, tooltip: str) -> None:
        self.badge.setText(text)
        self.badge.setToolTip(tooltip)
        self.badge.setAccessibleName(text)
        set_tone(self.badge, tone)


class KpiCard(Card):
    def __init__(self, label: str, value: str, caption: str = "") -> None:
        super().__init__(label)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("KpiValue")
        self.body.addWidget(self.value_label)
        self.caption_label = QLabel(caption)
        self.caption_label.setObjectName("Caption")
        self.caption_label.setVisible(bool(caption))
        self.body.addWidget(self.caption_label)


class ProgressBar(QProgressBar):
    def __init__(self, value: int = 0, tone: str = "neutral") -> None:
        super().__init__()
        self.setRange(0, 100)
        self.setValue(value)
        self.setTextVisible(False)
        set_tone(self, tone)


def primary_button(text: str, on_click: Callable[[], object] | None = None) -> QPushButton:
    """Main action. Without ``on_click`` the button is disabled: never a dead button."""
    return _button("PrimaryButton", text, on_click)


def secondary_button(text: str, on_click: Callable[[], object] | None = None) -> QPushButton:
    return _button("SecondaryButton", text, on_click)


def _button(name: str, text: str, on_click: Callable[[], object] | None) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    if on_click is None:
        button.setEnabled(False)
    else:
        button.clicked.connect(lambda _checked=False: on_click())
    return button


def text_field(placeholder: str = "", text: str = "") -> QLineEdit:
    field = QLineEdit(text)
    field.setPlaceholderText(placeholder)
    field.setClearButtonEnabled(True)
    return field


class EmptyState(QWidget):
    """What to show instead of data that does not exist yet (golden rule 1)."""

    def __init__(
        self,
        icon: str,
        title: str,
        text: str,
        tokens: Tokens,
        action: tuple[str, Callable[[], None]] | None = None,
    ) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 32, 24, 32)
        layout.setSpacing(8)
        self.icon_label = QLabel()
        self.icon_label.setPixmap(make_icon(icon, tokens.text_secondary, 32).pixmap(32, 32))
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("EmptyTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text_label = QLabel(text)
        self.text_label.setObjectName("Secondary")
        self.text_label.setWordWrap(True)
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        # No alignment flag on the wrapped text: it keeps its full height (no clipping).
        for widget in (self.icon_label, self.title_label, self.text_label):
            layout.addWidget(widget)
        self.action_button: QPushButton | None = None
        if action is not None:
            self.action_button = primary_button(*action)
            layout.addSpacing(8)
            layout.addWidget(self.action_button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)


MenuEntry = tuple[str, Callable[[], None]] | None  # None = separator


def build_menu(entries: Sequence[MenuEntry], parent: QWidget | None = None) -> QMenu:
    menu = QMenu(parent)
    for entry in entries:
        if entry is None:
            menu.addSeparator()
        else:
            label, callback = entry
            menu.addAction(label).triggered.connect(_trigger(callback))
    return menu


def _trigger(callback: Callable[[], None]) -> Callable[[bool], None]:
    def run(_checked: bool = False) -> None:
        callback()

    return run


def attach_context_menu(widget: QWidget, entries: Callable[[], Sequence[MenuEntry]]) -> None:
    """Right-click (or the menu key) opens a menu built at that moment from ``entries``."""
    widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def show(position: QPoint) -> None:
        build_menu(entries(), widget).exec(widget.mapToGlobal(position))

    widget.customContextMenuRequested.connect(show)


def form_row(form: QFormLayout, text: str, field: QWidget) -> None:
    """Form row whose label is centred on the field (QFormLayout aligns it to the top)."""
    label = QLabel(text)
    label.setMinimumHeight(field.sizeHint().height())
    label.setBuddy(field)
    form.addRow(label, field)


def plain_label(text: str = "") -> QLabel:
    """A label that never reads its text as HTML. Qt guesses rich text by default, and this
    screen shows text taken from documents (titles, file names, quotes): a ``<img src=...>``
    in a PDF would otherwise be interpreted, and could make Qt load a file or a network path.
    """
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def plain_tip(text: str) -> str:
    """A tooltip that shows ``text`` as is: tooltips also guess HTML, so the text is
    escaped inside an explicit rich-text paragraph."""
    return "<p style='white-space:pre'>" + html.escape(text) + "</p>"
