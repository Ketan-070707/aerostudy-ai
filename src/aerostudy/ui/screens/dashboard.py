"""Overview of locally declared study, chapter outcomes and recorded marks."""

from datetime import UTC, datetime
from statistics import mean

from PySide6.QtCore import QLocale, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget

from aerostudy.grades.engine import classify
from aerostudy.revision.history import study_week
from aerostudy.ui.components import Card, plain_label, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.grades import GradesScreen
from aerostudy.ui.screens.planning import Planning
from aerostudy.ui.screens.training import Training


class Activity(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.values: tuple[int, ...] = ()
        self.setFixedHeight(72)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        tokens = self.ctx.theme.tokens
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(tokens.border))
        for y in (6, 26, 46, 66):
            painter.drawLine(0, y, self.width(), y)
        painter.setPen(QPen(QColor(tokens.primary), 2))
        painter.setBrush(QColor(tokens.primary))
        top = max(1, max(self.values, default=0))
        previous: QPoint | None = None
        for i, value in enumerate(self.values):
            point = QPoint(round((i + 0.5) * self.width() / 7), 66 - round(60 * value / top))
            if previous is not None:
                painter.drawLine(previous, point)
            painter.drawEllipse(point, 3, 3)
            previous = point
        painter.end()


class Dashboard(QWidget):
    requested = Signal(str)
    open_profile = Signal()

    def __init__(self, ctx: UiContext, training: Training) -> None:
        super().__init__()
        self.ctx = ctx
        self.training = training
        self.planner: Planning | None = None
        self.grades: GradesScreen | None = None
        t = ctx.t
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        def panel(key: str, row: int, col: int, span: int = 1) -> Card:
            card = Card(t("plan." + key))
            layout.addWidget(card, row, col, 1, span)
            return card

        def field(card: Card) -> QLabel:
            label = plain_label()
            label.setWordWrap(True)
            card.body.addWidget(label)
            return label

        for column in range(4):
            layout.setColumnStretch(column, 1)
        self.duration = field(panel("declared", 0, 0))
        self.mastery = field(panel("average", 0, 1))
        self.due = panel("cards", 0, 2)
        self.exam = field(panel("exam", 0, 3))
        chart = panel("activity", 1, 0, 2)
        self.activity = Activity(ctx)
        chart.body.addWidget(self.activity)
        bars = QHBoxLayout()
        bars.setSpacing(0)
        chart.body.addLayout(bars)
        self.days: list[QLabel] = []
        locale = QLocale(ctx.services.config.settings.general.language)
        for day in range(7):
            label = plain_label(locale.dayName(day + 1, QLocale.FormatType.ShortFormat))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bars.addWidget(label, 1)
            self.days.append(label)
        self.hint = field(chart)
        review = panel("review", 1, 2, 2)
        self.reason = field(review)
        self.profile_button = secondary_button(t("plan.profile"), self.open_profile.emit)
        review.body.addWidget(self.profile_button)
        program = panel("today", 2, 0, 2)
        self.program = field(program)
        program.body.addWidget(
            secondary_button(t("plan.title"), lambda: self.requested.emit("planning"))
        )
        marks = panel("results", 2, 2, 2)
        self.results = field(marks)
        marks.body.addWidget(
            secondary_button(t("grades.title"), lambda: self.requested.emit("grades"))
        )

    def refresh(self, now: datetime | None = None) -> None:
        planner = self.planner
        grades = self.grades
        if planner is None or grades is None:
            return
        now = now or datetime.now(UTC)
        today = now.astimezone(planner.zone).date()
        t = self.ctx.t
        week = study_week(planner.agenda, now, planner.zone)
        available = planner.isEnabled()
        self.duration.setText(t("plan.time", n=week.total) if available else t("plan.io"))
        self.hint.setText(t("plan.declaration") if available else t("plan.io"))
        self.activity.values = week.minutes[: today.weekday() + 1] if available else ()
        self.activity.setVisible(bool(self.activity.values))
        self.activity.update()
        for i, label in enumerate(self.days):
            name = label.text().splitlines()[0]
            value = str(week.minutes[i]) if i < len(self.activity.values) else "—"
            label.setText(name + "\n" + value)
        lines: list[str] = []
        for item in week.today:
            when = item.start.astimezone(planner.zone).strftime("%H:%M")
            title = " · ".join(filter(None, [item.subject, item.chapter]))
            lines.append(("✓ " if item.done else "") + f"{when}  {title} · {item.minutes} min")
        self.program.setText(("\n".join(lines) or t("plan.noToday")) if available else t("plan.io"))
        rows = self.training.rows
        self.mastery.setText(
            t("plan.aggregate", pct=f"{mean(r.score.percent for r in rows):.0f}", n=len(rows))
            if rows
            else t("plan.noScores")
        )
        reasons: list[str] = []
        for index, r in sorted(enumerate(rows), key=lambda pair: pair[1].score.percent):
            if not r.pending:
                continue
            label = self.training.chapter.itemText(index).removeprefix("↻ ")
            reasons.append(
                t("plan.reason", name=label, pct=f"{r.score.percent:.0f}", n=r.score.total)
            )
            if len(reasons) == 3:
                break
        self.reason.setText("\n".join(reasons) or t("plan.noReview" if rows else "plan.noScores"))
        if not grades.tabs.isEnabled():
            self.results.setText(t("plan.unavailable"))
            self.exam.setText(t("plan.unavailable"))
            return
        entries = grades.book.entries
        exams = sorted(
            (e.day, e.label)
            for e in entries
            if e.day
            and e.day >= today
            and e.status == "real"
            and e.score is None
            and classify(e.kind) == "Partiel"
        )
        self.exam.setText(
            t("plan.countdown", n=(exams[0][0] - today).days, name=exams[0][1])
            if exams
            else t("plan.noExam")
        )
        if exams:
            exam_day, subject = exams[0]
            self.reason.setText(
                self.reason.text()
                + "\n"
                + t("plan.examWhy", name=subject, day=exam_day.strftime("%d/%m/%Y"))
            )
        recent = sorted(
            (
                (e.day, i, e)
                for i, e in enumerate(entries)
                if e.status == "real" and e.score is not None and e.day and e.day <= today
            ),
            reverse=True,
        )
        scores = [
            f"{day:%d/%m} · {entry.label} · {entry.score:g}/20" for day, _, entry in recent[:3]
        ]
        if grades.answer.text():
            scores.append(
                t(
                    "plan.simGoal",
                    scope=grades.scope.currentText(),
                    name=grades.sim_subject.currentText(),
                    value=grades.target.value(),
                )
            )
        self.results.setText("\n".join(scores) or t("plan.noMarks"))
