"""One-off cloud request. The worker waits without blocking the GUI thread."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from threading import Event

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.budget import CENT, Budget, usd
from aerostudy.ai.providers.base import Cancellation, ProviderError
from aerostudy.ai.providers.online import AnthropicProvider, OpenAIProvider, Preview
from aerostudy.ui.components import (
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext


@dataclass(frozen=True)
class Route:
    provider: type[OpenAIProvider] | type[AnthropicProvider]
    model: str


@dataclass
class Decision:
    preview: Preview
    cancel: Cancellation
    ready: Event = field(default_factory=Event)
    approved: bool = False


class RouteDialog(QDialog):
    def __init__(self, parent: QWidget, ctx: UiContext) -> None:
        super().__init__(parent)
        t = ctx.t
        self.setWindowTitle(t("online.choose"))
        self.setMinimumWidth(505)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        notice = plain_label(t("online.chooseNote"))
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.provider = QComboBox()
        self.provider.setAccessibleName(t("online.provider"))
        self.provider.addItems([t("online.chooseProvider"), "OpenAI", "Anthropic"])
        self.model = text_field(t("online.model"))
        self.model.setAccessibleName(t("online.model"))
        self.model.setMaxLength(160)
        layout.addWidget(self.provider)
        layout.addWidget(self.model)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(secondary_button(t("plan.cancel"), self.reject))
        self.next_button = primary_button(t("online.review"), self.accept)
        buttons.addWidget(self.next_button)
        layout.addLayout(buttons)
        self.provider.currentIndexChanged.connect(self.model.clear)
        self.provider.currentIndexChanged.connect(self.validate)
        self.model.textChanged.connect(self.validate)
        self.validate()

    def validate(self) -> None:
        self.next_button.setEnabled(self.route() is not None)

    def route(self) -> Route | None:
        choice = self.provider.currentIndex()
        model = self.model.text().strip()
        if choice not in (1, 2) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]*", model):
            return None
        return Route(OpenAIProvider if choice == 1 else AnthropicProvider, model)


class ConsentDialog(QDialog):
    def __init__(self, parent: QWidget, ctx: UiContext, preview: Preview) -> None:
        super().__init__(parent)
        t = ctx.t
        self.setWindowTitle(t("online.review"))
        self.resize(790, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        heading = plain_label(f"{preview.host}  ·  {preview.model}")
        heading.setObjectName("CardTitle")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        note = plain_label(t("online.disclose", url=f"https://{preview.host}{preview.path}"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.payload = QPlainTextEdit()
        self.payload.setReadOnly(True)
        self.payload.setAccessibleName(t("online.review"))
        self.payload.setPlainText(preview.body.decode("utf-8"))
        colors = ctx.theme.tokens
        self.payload.setStyleSheet(
            f"background: {colors.bg_elevated}; color: {colors.text_primary}; "
            f"border: 1px solid {colors.border}; padding: 8px;"
        )
        layout.addWidget(self.payload, 1)
        self.cost = plain_label()
        self.cost.setWordWrap(True)
        layout.addWidget(self.cost)
        self.consent = QCheckBox(t("online.consent"))
        layout.addWidget(self.consent)
        actions = QHBoxLayout()
        actions.addStretch()
        self.refuse = secondary_button(t("online.refuse"), self.reject)
        self.refuse.setDefault(True)
        actions.addWidget(self.refuse)
        self.send = primary_button(t("online.sendOnce"), self.accept)
        self.send.setAutoDefault(False)
        self.send.setEnabled(False)
        actions.addWidget(self.send)
        layout.addLayout(actions)
        try:
            snapshot = Budget(ctx.services.paths.data_dir).snapshot()
            remaining = min(
                snapshot.daily * CENT - snapshot.today.committed,
                snapshot.monthly * CENT - snapshot.month.committed,
            )
            text = t(
                "online.estimate",
                cost=usd(preview.cost),
                remaining=usd(max(0, remaining)),
                tokens=preview.outputs,
            )
            if remaining < preview.cost:
                text += "\n" + t("online.insufficient")
                self.consent.setEnabled(False)
                set_tone(self.cost, "warning")
            self.cost.setText(text)
        except ProviderError:
            self.consent.setEnabled(False)
            self.cost.setText(t("online.budgetError"))
        self.consent.toggled.connect(self.send.setEnabled)

    def accept(self) -> None:
        if self.consent.isEnabled() and self.consent.isChecked():
            super().accept()
