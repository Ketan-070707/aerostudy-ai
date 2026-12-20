"""Seeded exercise practice. No solver runs on the GUI thread."""

from datetime import UTC, datetime

from PySide6.QtCore import QElapsedTimer, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.exams.exercises import TOPICS, Exercise, generate, grade
from aerostudy.revision.training import record
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.course_quiz import CourseQuiz


class ExercisesScreen(QWidget):
    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        t = ctx.t
        self.task: TaskHandle[Exercise | str] | None = None
        self.active: Exercise | None = None
        self.last_submitted: str | None = None
        self.hints = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.controls = QWidget()
        top = QHBoxLayout(self.controls)
        top.setContentsMargins(0, 0, 0, 0)
        self.topic = QComboBox()
        self.topic.addItems([t("exo." + name) for name in TOPICS])
        self.seed = QSpinBox()
        self.seed.setRange(0, 999999)
        self.seed.setValue(1)
        self.start = primary_button(t("exo.start"), self.begin)
        self.next_draw = secondary_button(t("exo.next"), self.advance)
        top.addWidget(self.topic, 1)
        top.addWidget(plain_label(t("exo.seed")))
        top.addWidget(self.seed)
        top.addWidget(self.start)
        top.addWidget(self.next_draw)
        layout.addWidget(self.controls)
        extra = QHBoxLayout()
        self.timed = QCheckBox(t("exo.timer"))
        self.clock = QElapsedTimer()
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update_time)
        self.elapsed = plain_label()
        extra.addWidget(self.timed)
        extra.addWidget(self.elapsed)
        extra.addStretch()
        extra.addWidget(secondary_button(t("exo.course"), self.open_quiz))
        layout.addLayout(extra)
        self.timed.toggled.connect(self.toggle_timer)
        practice = Card()
        self.question = plain_label()
        self.question.setObjectName("ScreenTitle")
        self.rule = plain_label()
        self.rule.setObjectName("Secondary")
        self.help_text = plain_label()
        self.help_text.setObjectName("Secondary")
        self.response = text_field(t("exo.response"))
        self.response.setMaxLength(128)
        self.hint = secondary_button(t("exo.hint"), self.show_hint)
        self.check = primary_button(t("exo.check"), self.submit)
        row = QHBoxLayout()
        row.addWidget(self.response, 1)
        row.addWidget(self.hint)
        row.addWidget(self.check)
        self.result = plain_label()
        self.solution = plain_label()
        self.solution.setObjectName("CardTitle")
        for label in (self.question, self.rule, self.help_text, self.result, self.solution):
            label.setWordWrap(True)
        practice.body.addWidget(self.question)
        practice.body.addWidget(self.rule)
        practice.body.addLayout(row)
        practice.body.addWidget(self.help_text)
        practice.body.addWidget(self.result)
        practice.body.addWidget(self.solution)
        practice.body.addStretch()
        layout.addWidget(practice, 1)
        self.topic.currentIndexChanged.connect(self.clear)
        self.seed.valueChanged.connect(self.clear)
        self.response.textChanged.connect(self.reset_feedback)
        self.response.returnPressed.connect(self.submit)
        ctx.events.task_finished.connect(self.finished)
        self.clear()

    def open_quiz(self) -> None:
        dialog = CourseQuiz(self.ctx, self)
        dialog.exec()
        dialog.deleteLater()

    def update_time(self) -> None:
        self.elapsed.setText(self.ctx.t("exo.elapsed", time=self.clock.elapsed() // 1000))

    def toggle_timer(self) -> None:
        self.tick.stop()
        self.elapsed.clear()
        if self.timed.isChecked() and self.active:
            self.clock.start()
            self.update_time()
            self.tick.start(250)

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("exo.title"), self.ctx.t("exo.sub")

    def reset_feedback(self) -> None:
        self.result.clear()
        self.solution.hide()

    def clear(self) -> None:
        self.active = None
        self.toggle_timer()
        self.hints = 0
        self.help_text.clear()
        self.question.setText(self.ctx.t("exo.guide"))
        self.last_submitted = None
        self.response.clear()
        self.reset_feedback()
        self.rule.clear()
        self.enabled()

    def enabled(self) -> None:
        self.controls.setEnabled(self.task is None)
        ready = self.active is not None and self.task is None
        self.check.setEnabled(ready)
        self.response.setEnabled(ready)
        self.hint.setEnabled(ready and self.hints < 2)

    def target(self, topic: str) -> bool:
        if self.task:
            return True
        if (
            self.active
            and self.response.text().strip()
            and self.response.text().strip() != self.last_submitted
            and QMessageBox.question(self, self.ctx.t("exo.title"), self.ctx.t("training.replace"))
            != QMessageBox.StandardButton.Yes
        ):
            return False
        self.topic.setCurrentIndex(TOPICS.index(topic))
        self.advance()
        return True

    def advance(self) -> None:
        self.seed.setValue((self.seed.value() + 1) % 1000000)
        self.begin()

    def begin(self) -> None:
        if self.task:
            return
        self.clear()
        topic = TOPICS[self.topic.currentIndex()]
        seed = self.seed.value()

        def work(_task: TaskContext) -> Exercise | str:
            return generate(topic, seed)

        self.question.setText(self.ctx.t("exo.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("exo.start"), work)
        self.enabled()

    def show_hint(self) -> None:
        e = self.active
        if e:
            self.hints += 1
            suffix = "_hint" if self.hints == 1 else "_method"
            self.help_text.setText(self.ctx.t("exo." + e.topic + suffix, **e.params))
            self.enabled()

    def submit(self) -> None:
        e = self.active
        if e is None or self.task:
            return
        value = self.response.text()
        db = self.ctx.services.database.db
        stamp = datetime.now(UTC)
        changed = bool(value.strip()) and value.strip() != self.last_submitted

        def work(_task: TaskContext) -> Exercise | str:
            code = grade(e, value)
            if changed:
                record(db, e.topic, code, stamp)
            return code

        self.result.setText(self.ctx.t("exo.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("exo.check"), work)
        self.enabled()

    def finished(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        t = self.ctx.t
        if event.state != TaskState.SUCCEEDED:
            self.clear()
            self.result.setText(t(event.message_key or "error.generic", **dict(event.params)))
            return
        outcome = job.result()
        if isinstance(outcome, Exercise):
            self.active = outcome
            self.toggle_timer()
            self.question.setText(t("exo." + outcome.topic + "_q", **outcome.params))
            self.rule.setText(t("exo.symbol" if isinstance(outcome.value, str) else "exo.rule"))
        elif self.active:
            self.last_submitted = self.response.text().strip()
            e = self.active
            set_tone(self.result, "success" if outcome == "correct" else "warning")
            self.result.setText(t("exo." + outcome))
            if outcome not in ("invalid", "units"):
                self.solution.setText(
                    t("exo." + e.topic + "_method", **e.params)
                    + "\n"
                    + t("exo.answer", answer=e.answer)
                )
                self.solution.show()
                self.tick.stop()
        self.enabled()
        self.response.setFocus()
