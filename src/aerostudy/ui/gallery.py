"""Developer gallery of the reusable components (lot B2, task T-030).

Never reachable from the application (Ketan's choice): only ``scripts/screenshots.py`` and
the tests build it. Every value shown here is an example and is labelled as such.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.ui.components import (
    Card,
    EmptyState,
    KpiCard,
    ProgressBar,
    StatusBadge,
    ai_badge_text,
    build_menu,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext


def _noop() -> None:
    """Example buttons do nothing on purpose: this screen is never shown to users."""


class ComponentGallery(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.setObjectName("ContentArea")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        t = ctx.t
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 24, 32, 24)
        outer.setSpacing(16)
        top = QHBoxLayout()
        title = QLabel(t("gallery.title"))
        title.setObjectName("ScreenTitle")
        tag = QLabel(t("gallery.example"))
        tag.setObjectName("ExampleTag")
        top.addWidget(title)
        top.addWidget(tag, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addStretch(1)
        outer.addLayout(top)
        note = QLabel(t("gallery.note"))
        note.setObjectName("Secondary")
        note.setWordWrap(True)
        outer.addWidget(note)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(16)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        example = t("gallery.example")
        self.kpis = [
            KpiCard(t("gallery.kpi"), "42", example),
            KpiCard(t("gallery.kpi"), "7", example),
            KpiCard(t("gallery.kpi"), "3", example),
        ]
        for column, kpi in enumerate(self.kpis):
            grid.addWidget(kpi, 0, column)

        badges = Card(t("gallery.badges"))
        row = QHBoxLayout()
        for state in (AiState.ACTIVE, AiState.NO_MODEL, AiState.UNAVAILABLE):
            text, tone, _tip = ai_badge_text(ctx.services.translator, AiStatus(state), "")
            badge = StatusBadge()
            badge.setText(text)
            set_tone(badge, tone)
            row.addWidget(badge)
        row.addStretch(1)
        badges.body.addLayout(row)
        grid.addWidget(badges, 1, 0)

        progress = Card(t("gallery.progress"))
        for value, tone in ((25, "warning"), (60, "neutral"), (90, "success")):
            progress.body.addWidget(ProgressBar(value, tone))
        grid.addWidget(progress, 1, 1)

        fields = Card(t("gallery.fields"))
        fields.body.addWidget(text_field(t("gallery.field_placeholder")))
        buttons = QHBoxLayout()
        buttons.addWidget(primary_button(t("gallery.primary"), _noop))
        buttons.addWidget(secondary_button(t("gallery.secondary"), _noop))
        buttons.addWidget(primary_button(t("gallery.disabled")))
        buttons.addStretch(1)
        fields.body.addLayout(buttons)
        grid.addWidget(fields, 1, 2)

        empty = Card(t("gallery.empty"))
        empty.body.addWidget(
            EmptyState(
                "inbox",
                t("gallery.empty_title"),
                t("gallery.empty_text"),
                ctx.theme.tokens,
                (t("gallery.primary"), _noop),
            )
        )
        grid.addWidget(empty, 2, 0, 1, 2)

        menu_card = Card(t("gallery.menu"))
        self.menu = build_menu(
            [(t("gallery.menu_open"), _noop), None, (t("gallery.menu_copy"), _noop)], self
        )
        menu_card.body.addWidget(QLabel(t("gallery.menu_hint")))
        grid.addWidget(menu_card, 2, 2)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        grid.setRowStretch(3, 1)
