"""« Tester et gérer les modèles » in Settings > IA locale.

Three real actions on the local Ollama, each in a background task:

- test the chat model with a short fixed question (no document is sent), streamed, with a
  Stop button, then the real timings and token counts;
- download a model, only after a confirmation that shows its size, licence and the free
  disk space (CLAUDE.md: nothing is downloaded without the student's consent);
- free the memory of the models AeroStudy loaded itself (never another application's).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.catalog import SUGGESTED, SuggestedModel, free_space, suggestion
from aerostudy.ai.providers.base import Cancellation, ChatMessage, ChatResult, PullProgress
from aerostudy.ai.providers.ollama import chat_options, same_model, valid_model_name
from aerostudy.core.diagnostics import human_size
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.ui.components import ProgressBar, plain_label, secondary_button

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

TEST_TOKENS: Final = 160  # a short answer: the test measures, it does not teach
SPACE_MARGIN: Final = 1.1  # a download needs a little more than the model's size


class ModelPanel(QWidget):
    _answer = Signal(str)  # emitted by the worker thread, shown in the UI thread
    _progress = Signal(object)  # PullProgress, idem

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        t = ctx.t
        self._english = ctx.services.translator.language == "en"
        self._test: TaskHandle[ChatResult] | None = None
        self._test_cancel: Cancellation | None = None
        self._pull: TaskHandle[None] | None = None
        self._pull_cancel: Cancellation | None = None
        self._pull_model = ""
        self._release: TaskHandle[list[str]] | None = None
        # Replaced by tests to answer without a dialog.
        self.ask_model: Callable[[], str | None] = self._ask_model
        self.confirm: Callable[[str, str], bool] = self._confirm

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        title = plain_label(t("ai.manage.title"))
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        self.test_button = secondary_button(t("ai.test.button"), self.start_test)
        self.stop_button = secondary_button(t("ai.test.stop"), self.stop_test)
        self.stop_button.setVisible(False)
        self.download_button = secondary_button(t("ai.download.button"), self.start_download)
        self.release_button = secondary_button(t("ai.release.button"), self.release_memory)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (
            self.test_button,
            self.stop_button,
            self.download_button,
            self.release_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.answer = QPlainTextEdit()
        self.answer.setObjectName("ModelAnswer")
        self.answer.setReadOnly(True)
        self.answer.setMaximumHeight(110)
        self.answer.setAccessibleName(t("ai.test.answer"))
        self.answer.setVisible(False)
        layout.addWidget(self.answer)
        self.metrics = plain_label()
        self.metrics.setObjectName("Caption")
        self.metrics.setWordWrap(True)
        self.metrics.setVisible(False)
        layout.addWidget(self.metrics)

        self.download_bar = ProgressBar()
        self.download_label = plain_label()
        self.download_label.setObjectName("Caption")
        self.cancel_download = secondary_button(t("ai.download.cancel"), self.stop_download)
        download_row = QHBoxLayout()
        download_row.setSpacing(8)
        download_row.addWidget(self.download_bar, 1)
        download_row.addWidget(self.cancel_download)
        self.download_box = QWidget()
        box = QVBoxLayout(self.download_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        box.addWidget(self.download_label)
        box.addLayout(download_row)
        self.download_box.setVisible(False)
        layout.addWidget(self.download_box)

        self.status = plain_label()
        self.status.setObjectName("Caption")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        layout.addWidget(self.status)
        note = plain_label(t("ai.manage.note"))
        note.setObjectName("Caption")
        note.setWordWrap(True)
        layout.addWidget(note)

        self._answer.connect(self._show_answer, Qt.ConnectionType.QueuedConnection)
        self._progress.connect(self._show_progress, Qt.ConnectionType.QueuedConnection)
        ctx.events.task_finished.connect(self._on_task_finished)

    # ------------------------------------------------------------------ helpers

    def _say(self, text: str) -> None:
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def _num(self, value: float) -> str:
        text = f"{value:.1f}"
        return text if self._english else text.replace(".", ",")

    def _size(self, size: int | None) -> str:
        return self._ctx.t("ai.size_unknown") if size is None else human_size(size, self._english)

    @property
    def testing(self) -> bool:
        return self._test is not None

    @property
    def downloading(self) -> bool:
        return self._pull is not None

    # ------------------------------------------------------------------ test

    def start_test(self) -> bool:
        t = self._ctx.t
        ai = self._ctx.settings.settings.ai
        if self._test is not None:
            return False
        if not ai.chat_model:
            self._say(t("ai.test.no_model"))
            return False
        provider = self._ctx.services.ollama
        model = ai.chat_model
        options = replace(chat_options(ai), num_predict=TEST_TOKENS)
        messages = [ChatMessage("user", t("ai.test.question"))]
        cancel = Cancellation()

        def run(_task: TaskContext) -> ChatResult:
            return provider.chat(
                model, messages, options=options, on_text=self._answer.emit, cancel=cancel
            )

        self._test_cancel = cancel
        self.answer.clear()
        self.answer.setVisible(True)
        self.metrics.setText(t("ai.test.waiting", model=model))
        self.metrics.setVisible(True)
        self._say("")
        self.test_button.setVisible(False)
        self.stop_button.setVisible(True)
        self._test = self._ctx.services.tasks.submit(t("task.model_test"), run)
        return True

    def stop_test(self) -> None:
        if self._test_cancel is not None:
            self._test_cancel.cancel()  # closes the connection at once
        if self._test is not None:
            self._test.cancel()

    def _show_answer(self, text: str) -> None:
        if self._test is not None:
            self.answer.setPlainText(text)

    def _test_finished(self, event: TaskFinished, handle: TaskHandle[ChatResult]) -> None:
        t = self._ctx.t
        self._test = None
        self._test_cancel = None
        self.stop_button.setVisible(False)
        self.test_button.setVisible(True)
        if event.state is TaskState.SUCCEEDED:
            result = handle.result()
            self.answer.setPlainText(result.text)
            usage = result.usage
            first = usage.first_token_s
            speed = usage.tokens_per_s
            self.metrics.setText(
                t(
                    "ai.test.metrics",
                    model=result.model,
                    first="-" if first is None else self._num(first),
                    load=self._num(usage.load_s),
                    total=self._num(usage.total_s),
                    speed="-" if speed is None else self._num(speed),
                    prompt=usage.prompt_tokens,
                    answer=usage.answer_tokens,
                )
            )
        elif event.state is TaskState.CANCELLED:
            self.metrics.setText(t("ai.test.stopped"))
        else:
            self.metrics.setText(t(event.message_key or "ai.error.failed", **dict(event.params)))

    # ------------------------------------------------------------------ download

    def _ask_model(self) -> str | None:
        t = self._ctx.t
        items = [self._describe(s) for s in SUGGESTED]
        text, ok = QInputDialog.getItem(
            self, t("ai.download.title"), t("ai.download.choose"), items, 0, True
        )
        if not ok:
            return None
        return text.split(" — ", 1)[0].strip()

    def _describe(self, model: SuggestedModel) -> str:
        t = self._ctx.t
        return t(
            "ai.download.item",
            model=model.name,
            use=t(model.note_key),
            size=self._size(model.size_bytes),
            licence=model.licence,
        )

    def _confirm(self, title: str, text: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        return box.exec() == QMessageBox.StandardButton.Yes

    def start_download(self) -> bool:
        t = self._ctx.t
        if self._pull is not None:
            return False
        answer = self.ask_model()
        if answer is None:
            return False
        name = answer.strip()
        if not valid_model_name(name):
            self._say(t("ai.error.bad_name"))
            return False
        if any(same_model(name, m) for m in self._ctx.ai.status.models):
            self._say(t("ai.download.already", model=name))
            return False
        known = suggestion(name)
        size = known.size_bytes if known else None
        free = free_space()
        if size is not None and free is not None and free < size * SPACE_MARGIN:
            self._say(
                t("ai.download.no_space", model=name, size=self._size(size), free=self._size(free))
            )
            return False
        licence = t("ai.download.licence_unknown")
        if known is not None:
            licence = known.licence
            if not known.licence_confirmed:
                licence = t("ai.download.licence_unconfirmed", licence=known.licence)
        text = t(
            "ai.download.confirm",
            model=name,
            size=self._size(size) if size is not None else t("ai.download.size_later"),
            licence=licence,
            free=self._size(free),
        )
        if not self.confirm(t("ai.download.title"), text):
            return False
        provider = self._ctx.services.ollama
        cancel = Cancellation()

        def report(progress: PullProgress, task: TaskContext) -> None:
            task.report(progress.fraction, progress.status)
            self._progress.emit(progress)

        def run(task: TaskContext) -> None:
            provider.pull(name, lambda p: report(p, task), cancel)

        self._pull_cancel = cancel
        self._pull_model = name
        self.download_bar.setValue(0)
        self.download_label.setText(t("ai.download.started", model=name))
        self.download_box.setVisible(True)
        self.download_button.setEnabled(False)
        self._say("")
        self._pull = self._ctx.services.tasks.submit(t("task.model_download", model=name), run)
        _log.info("Download of %s confirmed by the user", name)
        return True

    def stop_download(self) -> None:
        if self._pull_cancel is not None:
            self._pull_cancel.cancel()
        if self._pull is not None:
            self._pull.cancel()

    def _show_progress(self, progress: PullProgress) -> None:
        if self._pull is None:
            return
        t = self._ctx.t
        if progress.total_bytes:
            self.download_bar.setRange(0, 100)
            self.download_bar.setValue(round(100 * (progress.fraction or 0)))
            self.download_label.setText(
                t(
                    "ai.download.progress",
                    model=self._pull_model,
                    done=self._size(progress.completed_bytes),
                    total=self._size(progress.total_bytes),
                )
            )
        else:
            self.download_bar.setRange(0, 0)  # size not known yet

    def _pull_finished(self, event: TaskFinished) -> None:
        t = self._ctx.t
        model = self._pull_model
        self._pull = None
        self._pull_cancel = None
        self.download_box.setVisible(False)
        self.download_bar.setRange(0, 100)
        self.download_button.setEnabled(True)
        if event.state is TaskState.SUCCEEDED:
            self._say(t("ai.download.done", model=model))
            self._ctx.ai.refresh()  # the new model appears in the lists
        elif event.state is TaskState.CANCELLED:
            self._say(t("ai.download.stopped", model=model))
        else:
            self._say(t(event.message_key or "ai.error.pull_failed", **dict(event.params)))

    # ------------------------------------------------------------------ memory

    def release_memory(self) -> bool:
        if self._release is not None:
            return False
        provider = self._ctx.services.ollama
        self.release_button.setEnabled(False)
        self._release = self._ctx.services.tasks.submit(
            self._ctx.t("task.model_release"), lambda _task: provider.release()
        )
        return True

    def _release_finished(self, event: TaskFinished, handle: TaskHandle[list[str]]) -> None:
        t = self._ctx.t
        self._release = None
        self.release_button.setEnabled(True)
        if event.state is not TaskState.SUCCEEDED:
            self._say(t(event.message_key or "ai.error.failed", **dict(event.params)))
            return
        freed = handle.result()
        if freed:
            self._say(t("ai.release.done", models=", ".join(freed)))
        else:
            self._say(t("ai.release.nothing"))

    # ------------------------------------------------------------------ tasks

    def _on_task_finished(self, event: TaskFinished) -> None:
        if self._test is not None and event.task_id == self._test.task_id:
            self._test_finished(event, self._test)
        elif self._pull is not None and event.task_id == self._pull.task_id:
            self._pull_finished(event)
        elif self._release is not None and event.task_id == self._release.task_id:
            self._release_finished(event, self._release)
