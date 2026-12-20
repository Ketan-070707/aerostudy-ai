"""Chapter feedback for the overview, based on submitted work only."""

from datetime import UTC, datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget

from aerostudy.exams.exercises import TOPICS
from aerostudy.revision.training import Report, reports
from aerostudy.ui.components import Card, plain_label, secondary_button
from aerostudy.ui.context import UiContext


class Training(QWidget):
    requested = Signal(str)

    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        self.rows: list[Report] = []
        t = ctx.t
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        left = Card(t("training.title"))
        right = Card(t("training.errors"))
        layout.addWidget(left, 1)
        layout.addWidget(right, 1)
        self.pending = plain_label()
        self.pending.setWordWrap(True)
        self.chapter = QComboBox()
        self.chapter.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.chapter.currentIndexChanged.connect(self.display)
        self.score = plain_label()
        self.score.setWordWrap(True)
        self.score.setToolTip(t("training.weight"))
        self.error = plain_label()
        self.error.setWordWrap(True)
        self.practice = secondary_button(t("training.practice"), self.start)
        left.body.addWidget(self.pending)
        left.body.addWidget(self.chapter)
        left.body.addWidget(self.score)
        right.body.addWidget(self.error)
        right.body.addWidget(self.practice)

    def refresh(self) -> None:
        t = self.ctx.t
        self.rows = reports(self.ctx.services.database.db, datetime.now(UTC))
        pending = sum(r.pending and r.topic in TOPICS for r in self.rows)
        self.pending.setText(t("training.pending", n=pending) if pending else t("training.done"))
        self.chapter.blockSignals(True)
        self.chapter.clear()
        for row in self.rows:
            if row.topic in TOPICS:
                label = t("exo." + row.topic)
            else:
                _, number, section = row.chapter.split(":", 2)
                label = t("training.course", number=number, section=section)
            self.chapter.addItem(("↻ " if row.pending else "") + label)
        self.chapter.blockSignals(False)
        self.chapter.setVisible(bool(self.rows))
        self.display(self.chapter.currentIndex())

    def display(self, index: int) -> None:
        t = self.ctx.t
        self.practice.hide()
        if index < 0:
            self.score.clear()
            self.error.setText(t("training.none"))
            return
        r = self.rows[index]
        s = r.score
        self.score.setText(
            t("training.score", percent=f"{s.percent:.0f}", total=s.total, recent=s.last_seven_days)
        )
        if not r.error:
            self.error.setText(t("training.clean"))
            return
        if r.error in ("partial", "wrong"):
            reason = t("training." + r.error)
        elif r.error == "blank":
            reason = t("exam.blank")
        else:
            reason = t("exo." + r.error).split(" · ")[-1]
        text = t("training.error", reason=reason, count=r.count, total=s.total)
        if r.previous_rate is not None:
            text += "\n" + t(
                "training.trend",
                before=min(s.total - 5, 5),
                old=f"{r.previous_rate:.0f}",
                new=f"{r.recent_rate:.0f}",
            )
        self.error.setText(text)
        self.practice.setVisible(r.topic in TOPICS)

    def start(self) -> None:
        if self.chapter.currentIndex() >= 0:
            self.requested.emit(self.rows[self.chapter.currentIndex()].topic)
