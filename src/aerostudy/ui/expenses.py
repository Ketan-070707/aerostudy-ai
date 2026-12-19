"""Local USD limits shared by optional online providers."""

import logging

from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from aerostudy.ai.budget import CENT, MAX_CENTS, Budget, pricing, usd
from aerostudy.ai.providers.base import ProviderError
from aerostudy.ui.components import Card, plain_label, primary_button, secondary_button, set_tone
from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)


class Expenses(QDialog):
    def __init__(self, parent: QWidget, ctx: UiContext) -> None:
        super().__init__(parent)
        self.t = t = ctx.t
        self.budget = Budget(ctx.services.paths.data_dir)
        self.setWindowTitle(t("online.expenses"))
        self.setMinimumWidth(630)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        title = plain_label(t("online.expenses"))
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        info = plain_label(t("online.budgetInfo"))
        info.setWordWrap(True)
        layout.addWidget(info)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.limits = (0, 0)
        self.fields: list[QDoubleSpinBox] = []
        self.labels: list[QLabel] = []
        for key in ("online.daily", "online.monthly"):
            card = Card(t(key))
            row.addWidget(card, 1)
            amount = QDoubleSpinBox()
            colors = ctx.theme.tokens
            amount.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            amount.setStyleSheet(
                f"QDoubleSpinBox {{ background: {colors.bg_elevated}; "
                f"color: {colors.text_primary}; "
                f"border: 1px solid {colors.border}; border-radius: 7px; padding: 6px 10px; }}"
                f"QDoubleSpinBox:focus {{ border: 1px solid {colors.accent}; }}"
            )
            amount.setAccessibleName(t(key))
            amount.setDecimals(2)
            amount.setRange(0, MAX_CENTS / 100)
            amount.setSuffix(" USD")
            amount.setSingleStep(1)
            card.body.addWidget(amount)
            details = plain_label()
            details.setWordWrap(True)
            card.body.addWidget(details)
            self.fields.append(amount)
            self.labels.append(details)
        self.policy = plain_label()
        self.policy.setWordWrap(True)
        layout.addWidget(self.policy)
        self.note = plain_label()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(secondary_button(t("online.close"), self.reject))
        self.save = primary_button(t("online.applyLimits"), self.apply_limits)
        actions.addWidget(self.save)
        layout.addLayout(actions)
        self.refresh()
        for field in self.fields:
            field.valueChanged.connect(self.note.clear)

    def refresh(self) -> None:
        try:
            prices = pricing()
            snap = self.budget.snapshot()
        except ProviderError:
            self.failure()
            return
        self.limits = (snap.daily, snap.monthly)
        self.policy.setText(
            self.t(
                "online.pricing",
                date=prices.as_of.isoformat(),
                prompt=usd(prices.maximum.prompt * CENT),
                answer=usd(prices.maximum.answer * CENT),
            )
        )
        for i, (cap, totals) in enumerate(((snap.daily, snap.today), (snap.monthly, snap.month))):
            self.fields[i].setValue(cap / 100)
            self.labels[i].setText(
                self.t(
                    "online.totals",
                    used=usd(totals.used),
                    held=usd(totals.held),
                    remaining=usd(max(0, cap * CENT - totals.committed)),
                    inputs=totals.inputs,
                    outputs=totals.outputs,
                )
            )

    def apply_limits(self) -> None:
        daily, monthly = [round(field.value() * 100) for field in self.fields]
        try:
            self.budget.configure(daily, monthly, expected=self.limits)
        except ProviderError:
            self.failure()
            return
        self.refresh()
        if self.save.isEnabled():
            self.note.setText(self.t("online.limitsSaved"))
            set_tone(self.note, "success")

    def failure(self) -> None:
        _log.warning("API budget unavailable")
        self.note.setText(self.t("online.budgetError"))
        set_tone(self.note, "danger")
        self.save.setEnabled(False)
