"""Review a conceptual question against a selected source without assigning an AI grade."""

from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from aerostudy.ai.local import is_local_url
from aerostudy.ai.providers.base import Cancellation
from aerostudy.ai.providers.ollama import chat_options
from aerostudy.core.errors import AeroStudyError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.exams.quiz import Quiz, parse_quiz, prompt
from aerostudy.revision.training import record_comparison
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.context import UiContext


class CourseQuiz(QDialog):
    progress = Signal(int)

    def __init__(self, ctx: UiContext, parent: QWidget):
        super().__init__(parent)
        self.ctx = ctx
        self.job: TaskHandle[Quiz] | None = None
        self.quiz: Quiz | None = None
        self.previous_answer = ""
        self.cancel = Cancellation()
        t = ctx.t
        self.setWindowTitle(t("exo.course"))
        self.resize(800, 590)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        notice = plain_label(t("exo.notice"))
        notice.setWordWrap(True)
        notice.setProperty("tone", "warning")
        layout.addWidget(notice)
        row = QHBoxLayout()
        self.docs = QComboBox()
        self.pages = QComboBox()
        self.mode = QComboBox()
        self.mode.addItems([t("exo.mc"), t("exo.open")])
        for doc in ctx.services.library.documents():
            self.docs.addItem(f"{doc.title} · v{doc.version}", doc.id)
        for widget in (self.docs, self.pages, self.mode):
            widget.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            widget.setMinimumContentsLength(8)
            row.addWidget(widget, 1)
        layout.addLayout(row)
        self.note = plain_label()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.start = primary_button(t("flash.generate"), self.run)
        self.stop = secondary_button(t("flash.stop"), self.abort)
        self.stop.hide()
        layout.addWidget(self.start)
        layout.addWidget(self.stop)
        self.question = plain_label()
        self.question.setObjectName("CardTitle")
        self.question.setWordWrap(True)
        layout.addWidget(self.question)
        self.choices = QComboBox()
        self.choices.setPlaceholderText(t("exo.choose"))
        self.choices.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        layout.addWidget(self.choices)
        self.answer = QPlainTextEdit()
        self.answer.setObjectName("PreviewText")
        self.answer.setPlaceholderText(t("exo.response"))
        layout.addWidget(self.answer, 1)
        self.reveal = secondary_button(t("exo.compare"), self.compare)
        layout.addWidget(self.reveal)
        self.solution = plain_label()
        self.solution.setWordWrap(True)
        layout.addWidget(self.solution)
        self.source = QPlainTextEdit()
        self.source.setObjectName("PreviewText")
        self.source.setReadOnly(True)
        layout.addWidget(self.source, 2)
        self.docs.currentIndexChanged.connect(self.load_doc)
        self.pages.currentIndexChanged.connect(self.reset)
        self.mode.currentIndexChanged.connect(self.reset)
        self.progress.connect(self.stream)
        ctx.events.task_finished.connect(self.finished_job)
        self.load_doc()

    def load_doc(self) -> None:
        self.pages.blockSignals(True)
        self.pages.clear()
        if self.docs.count():
            for unit in self.ctx.services.library.units(self.docs.currentData()):
                if unit.text.strip():
                    self.pages.addItem(
                        self.ctx.t("library.unit." + unit.kind, ref=unit.ref), unit.text[:3000]
                    )
        self.pages.blockSignals(False)
        self.reset()

    def reset(self) -> None:
        self.quiz = None
        self.previous_answer = ""
        self.answer.clear()
        self.answer.hide()
        self.choices.clear()
        self.choices.hide()
        self.question.clear()
        self.solution.clear()
        self.reveal.setEnabled(False)
        self.source.setPlainText(str(self.pages.currentData() or ""))
        self.source.show()
        self.start.setEnabled(bool(self.pages.count()))
        self.note.setText(
            self.ctx.t("flash.choose" if self.pages.count() else "flash.empty_source")
        )

    def busy(self, value: bool) -> None:
        for box in (self.pages, self.mode, self.docs):
            box.setEnabled(not value)
        self.start.setVisible(not value)
        self.stop.setVisible(value)

    def run(self) -> None:
        if self.job or not self.pages.count():
            return
        self.reset()
        services = self.ctx.services
        settings = services.config.settings
        ai = settings.ai
        if not ai.chat_model or not is_local_url(ai.ollama_url):
            self.note.setText(self.ctx.t("flash.local"))
            return
        multiple = self.mode.currentIndex() == 0
        messages = prompt(self.source.toPlainText(), multiple, settings.general.language)
        cancel = self.cancel = Cancellation()
        provider = services.ollama
        emit = self.progress.emit

        def work(task: TaskContext) -> Quiz:
            task.check_cancelled()
            result = provider.chat(
                ai.chat_model,
                messages,
                options=replace(chat_options(ai), think=False, num_predict=550, temperature=0.1),
                cancel=cancel,
                on_text=lambda text: emit(len(text)),
            )
            task.check_cancelled()
            try:
                return parse_quiz(result.text, multiple)
            except ValueError as exc:
                raise AeroStudyError(message_key="flash.bad_reply") from exc

        self.note.setText(self.ctx.t("flash.loading"))
        self.busy(True)
        self.job = services.tasks.submit(self.ctx.t("exo.course"), work)

    def stream(self, count: int) -> None:
        if self.job:
            self.note.setText(self.ctx.t("flash.loading") + f" {count}")

    def abort(self) -> None:
        if self.job:
            self.cancel.cancel()
            self.job.cancel()

    def reject(self) -> None:
        self.abort()
        super().reject()

    def finished_job(self, event: TaskFinished) -> None:
        if not self.job or event.task_id != self.job.task_id:
            return
        job, self.job = self.job, None
        self.busy(False)
        if self.cancel.cancelled or event.state == TaskState.CANCELLED:
            self.note.setText(self.ctx.t("flash.stopped"))
        elif event.state != TaskState.SUCCEEDED:
            self.note.setText(
                self.ctx.t(event.message_key or "ai.error.failed", **dict(event.params))
            )
        else:
            quiz = self.quiz = job.result()
            self.note.setText(
                self.ctx.t(
                    "flash.source", name=self.docs.currentText() + " · " + self.pages.currentText()
                )
            )
            self.source.hide()
            self.question.setText(quiz.question)
            if quiz.choices:
                self.choices.addItems(list(quiz.choices))
                self.choices.setCurrentIndex(-1)
                self.choices.show()
            else:
                self.answer.show()
            self.reveal.setEnabled(True)

    def compare(self) -> None:
        q = self.quiz
        if not q:
            return
        prefix = ""
        if q.choices:
            if self.choices.currentIndex() < 0:
                self.solution.setText(self.ctx.t("exo.choose"))
                return
            prefix = (
                self.ctx.t("exo.same" if self.choices.currentText() == q.answer else "exo.other")
                + "\n"
            )
        response = self.choices.currentText() if q.choices else self.answer.toPlainText().strip()
        if response and response != self.previous_answer:
            try:
                record_comparison(
                    self.ctx.services.database.db, self.docs.currentData(), bool(q.choices)
                )
                self.previous_answer = response
            except AeroStudyError as exc:
                self.note.setText(self.ctx.t(exc.message_key, **dict(exc.params)))
        self.solution.setText(prefix + self.ctx.t("exo.proposed", answer=q.answer, reason=q.reason))
        self.source.show()
