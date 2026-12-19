"""Session countdown. Timer ticks repaint, the monotonic clock measures time."""

from __future__ import annotations

import math
from time import monotonic

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QHideEvent
from PySide6.QtWidgets import QDialog, QHBoxLayout, QSpinBox, QVBoxLayout, QWidget

from aerostudy.revision.week import Booking
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.context import UiContext


class Pomodoro(QDialog):
    def __init__(self, parent: QWidget, ctx: UiContext, item: Booking):
        super().__init__(parent)
        self.host = parent
        self.item = item
        self.t = ctx.t
        self.deadline: float | None = None
        self.resting = False
        self.remaining = 0.0
        self.setWindowTitle(self.t("plan.timer"))
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(18)
        layout.addStretch()
        title = plain_label(" · ".join(filter(None, [item.subject, item.chapter])))
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        self.phase = plain_label()
        self.display = plain_label()
        self.display.setStyleSheet("font-size: 88px; font-weight: 600;")
        for label in (self.phase, self.display):
            layout.addWidget(label, 0, Qt.AlignmentFlag.AlignCenter)
        settings = QHBoxLayout()
        settings.addStretch()
        self.work = QSpinBox()
        self.rest = QSpinBox()
        for field, key, value in [(self.work, "plan.work", 25), (self.rest, "plan.rest", 5)]:
            field.setRange(1, 90)
            field.setValue(value)
            field.setSuffix(" min")
            field.setAccessibleName(self.t(key))
            field.valueChanged.connect(self.reset_cycle)
            settings.addWidget(plain_label(self.t(key)))
            settings.addWidget(field)
        settings.addStretch()
        layout.addLayout(settings)
        actions = QHBoxLayout()
        actions.addStretch()
        self.play = primary_button("", self.toggle)
        self.focus_button = secondary_button(self.t("plan.focus"), self.toggle_focus)
        actions.addWidget(self.play)
        actions.addWidget(secondary_button(self.t("plan.reset"), self.reset_cycle))
        actions.addWidget(self.focus_button)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addWidget(
            secondary_button(self.t("plan.quit"), self.close), 0, Qt.AlignmentFlag.AlignCenter
        )
        layout.addStretch()
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.tick)
        self.reset_cycle()

    def reset_cycle(self) -> None:
        self.timer.stop()
        self.deadline = None
        self.resting = False
        self.remaining = self.work.value() * 60
        self.work.setEnabled(True)
        self.rest.setEnabled(True)
        self.refresh_display()

    def toggle(self) -> None:
        if self.deadline is None:
            self.deadline = monotonic() + self.remaining
            self.work.setEnabled(False)
            self.rest.setEnabled(False)
            self.timer.start()
        else:
            self.tick()
            self.timer.stop()
            self.deadline = None
        self.refresh_display()

    def tick(self) -> None:
        if self.deadline is None:
            return
        self.remaining = self.deadline - monotonic()
        if self.remaining <= 0:
            # Never count unattended time as a new work period.
            self.timer.stop()
            self.deadline = None
            self.resting = not self.resting
            self.remaining = (self.rest if self.resting else self.work).value() * 60
        self.refresh_display()

    def refresh_display(self) -> None:
        m, s = divmod(math.ceil(self.remaining), 60)
        self.display.setText(f"{m:02}:{s:02}")
        self.phase.setText(self.t("plan.rest" if self.resting else "plan.work"))
        self.play.setText(self.t("plan.pause" if self.deadline is not None else "plan.run"))

    def toggle_focus(self) -> None:
        active = not self.isFullScreen()
        self.host.setProperty("focusMode", active)
        self.focus_button.setText(self.t("plan.normal" if active else "plan.focus"))
        if active:
            self.showFullScreen()
        else:
            self.showNormal()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt override
        self.host.setProperty("focusMode", False)
        self.timer.stop()
        super().hideEvent(event)
