"""Local spoken practice on a submitted exam. No writes to the original attempt."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QHideEvent, QKeyEvent
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.exams.marking import evaluate
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.dictation import Dictation
from aerostudy.ui.screens.score_input import ScoreInput

if TYPE_CHECKING:
    from PySide6.QtTextToSpeech import QTextToSpeech

    from aerostudy.ui.screens.exam_review import ExamReviewPanel

_log = logging.getLogger(__name__)


class OralExam(QDialog):
    def __init__(self, panel: ExamReviewPanel) -> None:
        super().__init__(panel)
        assert panel.run and panel.run.closed and panel.run.items
        self.items = panel.run.items
        self.panel = panel
        self.ctx = panel.ctx
        self.job: TaskHandle[str] | None = None
        self.engine: QTextToSpeech | None = None
        self.index = 0
        self.earned = 0.0
        self.credit: float | None = None
        self.retry = False
        self.speech = ""
        t = self.ctx.t
        self.setWindowTitle(t("viva.title"))
        self.resize(760, 550)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)
        self.title = plain_label()
        self.title.setObjectName("CardTitle")
        self.title.setWordWrap(True)
        root.addWidget(self.title)
        note = plain_label(t("viva.note"))
        note.setWordWrap(True)
        root.addWidget(note)
        self.detail = QPlainTextEdit()
        self.detail.setObjectName("PreviewText")
        self.detail.setReadOnly(True)
        self.detail.setAccessibleName(t("viva.title"))
        root.addWidget(self.detail, 3)
        self.response = QPlainTextEdit()
        self.response.setObjectName("PreviewText")
        self.response.setPlaceholderText(t("viva.placeholder"))
        self.response.setAccessibleName(t("viva.placeholder"))
        root.addWidget(self.response, 2)
        self.status = plain_label()
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.points = ScoreInput(self.ctx.theme)
        self.points.setDecimals(4)
        self.points.setSingleStep(0.5)
        self.points.setAccessibleName(t("viva.self"))
        self.play = secondary_button(t("viva.replay"), self.replay)
        self.dictate = secondary_button(t("voice.dictate"), self.record)
        self.submit = primary_button(t("exam.reply"), self.check)
        self.next = primary_button(t("exam.next"), self.advance)
        self.leave = secondary_button(t("viva.leave"), self.reject)
        actions = QHBoxLayout()
        for button in (self.play, self.dictate, self.leave, self.submit, self.next):
            button.setAutoDefault(False)
        actions.addWidget(self.play)
        actions.addWidget(self.dictate)
        actions.addStretch()
        actions.addWidget(self.points)
        actions.addWidget(self.submit)
        actions.addWidget(self.next)
        actions.addWidget(self.leave)
        root.addLayout(actions)
        self.response.textChanged.connect(self.validate)
        self.ctx.events.task_finished.connect(self.finished_job)
        self.question()

    def question(self) -> None:
        q = self.items[self.index]
        self.retry = False
        self.title.setText(f"{self.index + 1}/{len(self.items)} · {q.item.section}")
        self.detail.setPlainText(self.panel.card(q)[0])
        self.response.clear()
        self.response.setReadOnly(False)
        self.points.hide()
        self.next.hide()
        self.dictate.show()
        self.submit.show()
        self.validate()
        self.speech = self.detail.toPlainText()

    def validate(self) -> None:
        self.submit.setEnabled(bool(self.response.toPlainText().strip()) and self.job is None)

    def stop_voice(self) -> None:
        engine, self.engine = self.engine, None
        if engine is not None:
            engine.stop()
            engine.deleteLater()
        self.play.setText(self.ctx.t("viva.replay"))

    def replay(self) -> None:
        if self.engine is not None:
            self.stop_voice()
            return
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            if "winrt" not in QTextToSpeech.availableEngines():
                self.unavailable()
                return
            engine = QTextToSpeech("winrt", self)
            self.engine = engine
            if engine.state() != QTextToSpeech.State.Ready:
                self.unavailable()
                return

            def changed(state: QTextToSpeech.State) -> None:
                if self.engine is not engine:
                    return
                if state == QTextToSpeech.State.Error:
                    self.unavailable()
                elif state == QTextToSpeech.State.Ready:
                    self.stop_voice()

            engine.stateChanged.connect(changed)
            self.play.setText(self.ctx.t("voice.stop"))
            engine.say(self.speech)
        except (RuntimeError, ImportError, OSError):
            self.unavailable()

    def unavailable(self) -> None:
        _log.warning("Windows speech synthesis unavailable in oral exam")
        self.stop_voice()
        self.status.setText(self.ctx.t("voice.error"))

    def event(self, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Escape
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self.engine:
            self.stop_voice()
            event.accept()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self.stop_voice()
        if self.job:
            self.job.cancel()
            self.job = None
        super().hideEvent(event)

    def record(self) -> None:
        self.stop_voice()
        dialog = Dictation(self, self.ctx)
        try:
            if dialog.exec() and dialog.text:
                if self.response.textCursor().hasSelection():
                    self.response.insertPlainText(dialog.text)
                else:
                    self.response.appendPlainText(dialog.text)
                self.response.setFocus()
        finally:
            dialog.deleteLater()

    def check(self) -> None:
        answer = self.response.toPlainText().strip()
        if not answer or self.job or self.response.isReadOnly():
            return
        self.stop_voice()
        q = self.items[self.index]

        def work(task: TaskContext) -> str:
            task.check_cancelled()
            return evaluate(q, answer)

        self.status.setText(self.ctx.t("exam.loading"))
        self.response.setReadOnly(True)
        self.dictate.setEnabled(False)
        self.play.setEnabled(False)
        self.submit.setEnabled(False)
        self.job = self.ctx.services.tasks.submit(self.ctx.t("viva.title"), work)

    def finished_job(self, event: TaskFinished) -> None:
        if not self.job or self.job.task_id != event.task_id:
            return
        job, self.job = self.job, None
        self.dictate.setEnabled(True)
        self.play.setEnabled(True)
        t = self.ctx.t
        self.status.clear()
        if event.state != TaskState.SUCCEEDED:
            self.status.setText(t(event.message_key or "error.generic", **dict(event.params)))
            self.response.setReadOnly(False)
            self.validate()
            return
        code = job.result()
        q = self.items[self.index]
        if code != "correct" and not self.retry:
            self.retry = True
            self.speech = t("exam.follow") + "\n" + q.item.method
            self.response.setReadOnly(False)
            self.response.selectAll()
            self.response.setFocus()
            self.validate()
        else:
            self.credit = None if code == "open" else q.item.points if code == "correct" else 0.0
            self.speech = self.panel.reason(code) + "\n" + self.panel.card(q)[1]
            if self.credit is None:
                self.points.setMaximum(q.item.points)
                self.points.setSuffix(f" / {q.item.points:g}")
                self.points.setValue(0)
                self.points.show()
                self.status.setText(t("viva.self"))
                self.speech += "\n" + t("viva.self")
            else:
                self.status.setText(f"{self.credit:g} / {q.item.points:g}")
            self.submit.hide()
            self.dictate.hide()
            self.next.setText(
                t("exam.finish_oral" if self.index + 1 == len(self.items) else "exam.next")
            )
            self.next.show()
        self.detail.appendPlainText("\n" + self.speech)
        self.replay()

    def advance(self) -> None:
        if self.next.isHidden():
            return
        self.stop_voice()
        self.next.hide()
        self.earned += self.points.value() if self.credit is None else self.credit
        self.index += 1
        self.status.clear()
        if self.index < len(self.items):
            self.question()
        else:
            total = sum(q.item.points for q in self.items)
            score = round(20 * self.earned / total, 2)
            self.speech = self.ctx.t("viva.score", score=f"{score:g}")
            self.title.setText(self.speech)
            self.points.hide()
            self.response.hide()
            self.detail.setPlainText(
                self.ctx.t("viva.end", earned=f"{self.earned:g}", total=f"{total:g}")
            )
        self.replay()
