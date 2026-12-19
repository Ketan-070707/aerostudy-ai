"""Assistant screen: questions on the courses, answers with sources that open the page.

The course is on the left (the page of a clicked source), the conversation on the right
(mock-up 2). Answers stream in, Stop (or Esc) interrupts at once. A citation chip shows the
document and page stored with the answer, never a place written by the model. Formulas are
shown as LaTeX text for now (T-061).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Final, cast

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.budget import Budget as Spending
from aerostudy.ai.embeddings import Embedder
from aerostudy.ai.providers.base import Cancellation, ChatOptions
from aerostudy.ai.providers.ollama import chat_options
from aerostudy.ai.providers.online import Preview
from aerostudy.core.errors import TaskCancelledError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.documents.preview import Rect, select_text
from aerostudy.rag.assistant import (
    Assistant,
    Citation,
    MessageInfo,
    Reply,
    Scope,
    Selection,
)
from aerostudy.rag.prompting import MODES
from aerostudy.ui.components import (
    Card,
    EmptyState,
    plain_label,
    plain_tip,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.consent import ConsentDialog, Decision, Route, RouteDialog
from aerostudy.ui.math_view import (
    MathViewLike,
    calculation_candidates,
    has_math,
    make_math_view,
    math_available,
)
from aerostudy.ui.screens.library import IconSet, PreviewPane, SafeTextBrowser, confirm
from aerostudy.ui.screens.verifier import Verifier
from aerostudy.ui.search_controller import TEXT_TASKS
from aerostudy.ui.theme import Tokens, make_icon

if TYPE_CHECKING:
    from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

TITLE_CHARS: Final = 48  # in the scope and conversation lists


def _short(text: str, limit: int = TITLE_CHARS) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class AnswerText(SafeTextBrowser):
    """Markdown shown as data (nothing loaded), as tall as its text: the conversation
    scrolls, not each message."""

    def __init__(self, placeholder: str) -> None:
        super().__init__(placeholder)
        self.setObjectName("AnswerText")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def show_markdown(self, text: str) -> None:
        super().show_markdown(text)
        self._fit()

    def _fit(self) -> None:
        document = self.document()
        document.setTextWidth(max(120, self.viewport().width()))
        self.setFixedHeight(int(document.size().height()) + 6)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()


class MessageView(QFrame):
    """A question, or an answer with its warnings and sources."""

    open_citation = Signal(object)  # Citation

    def __init__(self, ctx: UiContext, role: str) -> None:
        super().__init__()
        self._ctx = ctx
        self.role = role
        self.setObjectName("UserMessage" if role == "user" else "AssistantMessage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)
        self.column = layout
        self.author = plain_label(ctx.t("assistant.you" if role == "user" else "assistant.name"))
        self.author.setObjectName("MessageAuthor")
        layout.addWidget(self.author)
        self.body = AnswerText(ctx.t("library.preview.image_removed"))
        layout.addWidget(self.body)
        self.warnings = plain_label()
        self.warnings.setWordWrap(True)
        set_tone(self.warnings, "warning")
        self.warnings.setVisible(False)
        layout.addWidget(self.warnings)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(6)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chip_box = QWidget()
        chip_column = QVBoxLayout(self.chip_box)
        chip_column.setContentsMargins(0, 0, 0, 0)
        chip_column.addLayout(self.chips)
        self.chip_box.setVisible(False)
        layout.addWidget(self.chip_box)
        self.details = plain_label()
        self.details.setObjectName("Caption")
        self.details.setVisible(False)
        layout.addWidget(self.details)
        self.chip_buttons: list[tuple[Citation, QWidget]] = []
        self.math: MathViewLike | None = None  # finished answers with formulas (T-061)
        self.verifier: Verifier | None = None
        self.math_text = ""
        ctx.theme.changed.connect(self._on_theme)

    def set_text(self, text: str) -> None:
        """Plain view: questions, and answers while they are being written."""
        if self.verifier is not None:
            self.verifier.clear()
            self.verifier.hide()
        if self.math is not None:
            cast(QWidget, self.math).hide()
        self.body.show()
        self.body.show_markdown(text)

    def set_answer(self, text: str, *, complete: bool = True) -> None:
        """A finished answer: its formulas are drawn by KaTeX when they can be."""
        self.set_text(text)
        if complete and self.role == "assistant" and (claims := calculation_candidates(text)):
            if self.verifier is None:
                self.verifier = Verifier(self._ctx)
                self.column.insertWidget(self.column.indexOf(self.warnings), self.verifier)
            self.verifier.load(claims)
        if self.role == "user" or not has_math(text) or not math_available():
            return
        if self.math is None:
            view = make_math_view(self)
            self.column.insertWidget(self.column.indexOf(self.body) + 1, view)
            self.math = cast("MathViewLike", view)
        cast(QWidget, self.math).show()
        self.math_text = text
        self.math.show_answer(text, self._ctx.theme.tokens)
        self.body.setVisible(False)

    def _on_theme(self, tokens: Tokens) -> None:
        if self.math is not None:
            self.math.show_answer(self.math_text, tokens)

    def show_message(self, message: MessageInfo) -> None:
        t = self._ctx.t
        if message.role == "user":
            self.set_text(message.content)
            return
        self.set_answer(message.content or t("assistant.not_found"), complete=not message.stopped)
        lines: list[str] = []
        if message.no_passages:
            lines.append(t("assistant.flag.no_passages"))
        elif message.out_of_courses:
            lines.append(t("assistant.flag.out_of_courses"))
        elif message.uncited:
            lines.append(t("assistant.flag.uncited"))
        if message.removed:
            lines.append(t("assistant.flag.removed", count=len(message.removed)))
        if message.stopped:
            lines.append(t("assistant.flag.stopped"))
        self.warnings.setText("\n".join(lines))
        self.warnings.setVisible(bool(lines))
        self._show_chips(message.citations)
        total = message.usage.get("total_s")
        if message.model and isinstance(total, int | float):
            seconds = f"{total:.1f}"
            if self._ctx.services.translator.language != "en":
                seconds = seconds.replace(".", ",")
            self.details.setText(t("assistant.details", model=message.model, seconds=seconds))
            self.details.setVisible(True)

    def _show_chips(self, citations: list[Citation]) -> None:
        library = self._ctx.services.library
        for citation in citations:
            document = library.document(citation.document_id)
            title = document.title if document is not None else citation.title
            where = self._ctx.t(f"library.unit.{citation.unit_kind}", ref=citation.unit_ref)
            text = self._ctx.t(
                "assistant.source", n=citation.number, title=_short(title, 32), where=where
            )
            button = secondary_button(text, lambda c=citation: self.open_citation.emit(c))
            button.setObjectName("SourceChip")
            button.setToolTip(plain_tip(f"{title} — {where}"))
            if document is None:
                button.setEnabled(False)
                button.setToolTip(self._ctx.t("assistant.source_gone"))
            self.chips.addWidget(button)
            self.chip_buttons.append((citation, button))
        self.chips.addStretch(1)
        self.chip_box.setVisible(bool(citations))


class AssistantScreen(QWidget):
    paid_active = Signal(bool)
    answer_measured = Signal(object)
    review_requested = Signal(object)
    _partial = Signal(str)  # emitted by the worker thread, shown in the UI thread

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        t = ctx.t
        self.icons = IconSet(ctx)
        self._conversation: int | None = None
        self._task: TaskHandle[Reply] | None = None
        self._cancel: Cancellation | None = None
        self._pending: MessageView | None = None
        self._preview_document: int | None = None
        # What the worker uses, read in the UI thread just before each question.
        self._model = ""
        self._options = ChatOptions()
        self._embedder: Embedder | None = None
        self.assistant = Assistant(
            ctx.services.database.db,
            ctx.services.search,
            lambda: ctx.services.ollama,
            lambda: self._model,
            lambda: self._options,
            lambda: self._embedder,
            lambda kind, ref: t(f"library.unit.{kind}", ref=ref),
        )
        self.messages: list[MessageView] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.history = QComboBox()
        self.history.setAccessibleName(t("assistant.history"))
        self.history.setToolTip(t("assistant.history"))
        self.history.setMinimumWidth(220)
        self.history.activated.connect(self._on_history)
        self.new_button = secondary_button(t("assistant.new"), self.new_conversation)
        self.icons.set(self.new_button, "plus")
        self.delete_button = secondary_button("", self.delete_conversation)
        self.icons.set(self.delete_button, "trash")
        self.delete_button.setToolTip(t("assistant.delete"))
        self.delete_button.setAccessibleName(t("assistant.delete"))
        self.scope = QComboBox()
        self.scope.setAccessibleName(t("assistant.scope"))
        self.scope.setToolTip(t("assistant.scope"))
        self.scope.setMinimumWidth(200)
        self.scope.activated.connect(self._on_scope)
        self.mode = QComboBox()
        self.mode.setAccessibleName(t("assistant.mode"))
        self.mode.setToolTip(t("assistant.mode"))
        for item in MODES:
            self.mode.addItem(t(f"assistant.mode.{item.key}"), item.key)
        self.profile_summary: Callable[[], str] = str
        self.preferred_mode = "detailed"
        self.mode.setCurrentIndex(self.mode.findData(self.preferred_mode))
        self.mode.activated.connect(self._on_mode)
        bar.addWidget(self.history, 1)
        bar.addWidget(self.new_button)
        bar.addWidget(self.delete_button)
        bar.addSpacing(12)
        bar.addWidget(self.scope, 1)
        bar.addWidget(self.mode)
        root.addLayout(bar)

        self.content = QStackedWidget()
        self.empty = EmptyState(
            "library", t("assistant.empty.title"), t("assistant.empty.text"), ctx.theme.tokens
        )
        self.content.addWidget(self.empty)

        # Left: the course page of the last source clicked.
        left = Card()
        self.preview_title = plain_label(t("assistant.preview.title"))
        self.preview_title.setObjectName("CardTitle")
        left.body.addWidget(self.preview_title)
        self.preview_hint = plain_label(t("assistant.preview.hint"))
        self.preview_hint.setObjectName("Secondary")
        self.preview_hint.setWordWrap(True)
        left.body.addWidget(self.preview_hint)
        self.preview = PreviewPane(ctx)
        self.preview.highlight_button.setText(t("assistant.explain"))
        self.preview.highlight_button.setToolTip(t("assistant.explain_tip"))
        self.preview.highlight_requested.connect(self.explain_area)
        self.preview.setVisible(False)
        left.body.addWidget(self.preview, 1)

        # Right: the conversation.
        right = Card(t("assistant.conversation"))
        self.thread_scroll = QScrollArea()
        self.thread_scroll.setWidgetResizable(True)
        self.thread_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.thread_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thread_box = QWidget()
        self.thread_box.setObjectName("ConversationThread")
        self.thread_layout = QVBoxLayout(self.thread_box)
        self.thread_layout.setContentsMargins(0, 0, 6, 0)
        self.thread_layout.setSpacing(10)
        self.intro = plain_label(t("assistant.intro"))
        self.intro.setObjectName("Secondary")
        self.intro.setWordWrap(True)
        self.thread_layout.addWidget(self.intro)
        self.thread_layout.addStretch(1)
        self.thread_scroll.setWidget(self.thread_box)
        right.body.addWidget(self.thread_scroll, 1)
        self.status = plain_label()
        self.status.setObjectName("Caption")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        right.body.addWidget(self.status)
        ask_row = QHBoxLayout()
        ask_row.setSpacing(8)
        self.question = text_field(t("assistant.placeholder"))
        self.question.setAccessibleName(t("assistant.placeholder"))
        self.question.setMaxLength(4000)
        self.question.returnPressed.connect(self.send)
        self.send_button = primary_button(t("assistant.send"), self.send)
        self.icons.set(self.send_button, "send", "on_primary")
        self.stop_button = secondary_button(t("assistant.stop"), self.stop)
        self.icons.set(self.stop_button, "square")
        self.stop_button.setToolTip(t("assistant.stop_tip"))
        self.stop_button.setVisible(False)
        ask_row.addWidget(self.question, 1)
        self.paid_button = secondary_button(t("online.paid"), self.choose_online)
        self.paid_button.setToolTip(t("online.chooseNote"))
        self.online_draft = ""
        self.review_requested.connect(self.review_online, Qt.ConnectionType.QueuedConnection)
        self.dictate_button = secondary_button(t("voice.dictate"), self.dictate)
        ask_row.addWidget(self.dictate_button)
        ask_row.addWidget(self.paid_button)
        ask_row.addWidget(self.send_button)
        ask_row.addWidget(self.stop_button)
        right.body.addLayout(ask_row)
        self.scope_note = plain_label(t("assistant.limits"))
        self.scope_note.setObjectName("Caption")
        self.scope_note.setWordWrap(True)
        right.body.addWidget(self.scope_note)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(left)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 5)
        self.splitter.setStretchFactor(1, 6)
        self.content.addWidget(self.splitter)
        root.addWidget(self.content, 1)

        self._partial.connect(self._show_partial, Qt.ConnectionType.QueuedConnection)
        ctx.events.task_finished.connect(self._on_task_finished)
        self._text_tasks = {t(k) for k in TEXT_TASKS}
        ctx.theme.changed.connect(self._on_theme)
        self.refresh()

    # ------------------------------------------------------------------ header and lists

    def _on_theme(self, tokens: Tokens) -> None:
        self.icons.apply(tokens)
        self.preview.icons.apply(tokens)
        self.empty.icon_label.setPixmap(
            make_icon("library", tokens.text_secondary, 32).pixmap(32, 32)
        )

    def header_texts(self) -> tuple[str, str]:
        return self._ctx.t("screen.assistant"), self._ctx.t("assistant.subtitle")

    @property
    def busy(self) -> bool:
        return self._task is not None

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()  # documents may have been imported or renamed meanwhile

    def refresh(self) -> None:
        has_documents = bool(self._ctx.services.library.documents())
        self.content.setCurrentWidget(self.splitter if has_documents else self.empty)
        self._fill_scopes()
        self._fill_history()

    def _fill_scopes(self) -> None:
        t = self._ctx.t
        current: object = self.scope.currentData()
        self.scope.clear()
        self.scope.addItem(t("assistant.scope.all"), ("all", ""))
        for subject in self.assistant.subjects():
            self.scope.addItem(
                t("assistant.scope.subject", name=_short(subject)), ("subject", subject)
            )
        for document in self._ctx.services.library.documents():
            self.scope.addItem(
                t("assistant.scope.document", name=_short(document.title)),
                ("document", str(document.id)),
            )
        self._select_scope(current if current is not None else ("all", ""))

    def _select_scope(self, data: object) -> None:
        index = self.scope.findData(data)
        self.scope.setCurrentIndex(max(0, index))

    def _fill_history(self) -> None:
        t = self._ctx.t
        self.history.clear()
        self.history.addItem(t("assistant.history.new"), None)
        for conversation in self.assistant.conversations():
            title = conversation.title or t("assistant.untitled")
            self.history.addItem(_short(title), conversation.id)
        self.history.setCurrentIndex(max(0, self.history.findData(self._conversation)))
        self.delete_button.setEnabled(self._conversation is not None)

    def current_scope(self) -> Scope:
        data = self.scope.currentData()
        if isinstance(data, tuple) and len(data) == 2:  # pyright: ignore[reportUnknownArgumentType]
            kind, value = data  # pyright: ignore[reportUnknownVariableType]
            return Scope(str(kind), str(value))  # pyright: ignore[reportUnknownArgumentType]
        return Scope()

    # ------------------------------------------------------------------ conversations

    def _on_history(self, _index: int) -> None:
        if self.busy:
            self.history.setCurrentIndex(max(0, self.history.findData(self._conversation)))
            return
        data = self.history.currentData()
        if isinstance(data, int):
            self.open_conversation(data)
        else:
            self.new_conversation()

    def open_conversation(self, conversation_id: int) -> None:
        info = self.assistant.conversation(conversation_id)
        if info is None:
            return
        self._conversation = conversation_id
        self._clear_thread()
        self._select_scope((info.scope.kind, info.scope.value))
        self.mode.setCurrentIndex(max(0, self.mode.findData(info.mode)))
        for message in self.assistant.messages(conversation_id):
            self._add_message(message)
        self._say("")
        self._fill_history()
        self._scroll_to_end()

    def set_preferred_mode(self, key: str) -> None:
        self.preferred_mode = key
        if self._conversation is None and not self.busy and not self.question.text().strip():
            self.mode.setCurrentIndex(self.mode.findData(key))

    def new_conversation(self) -> None:
        if self.busy:
            return
        self._conversation = None
        self.mode.setCurrentIndex(self.mode.findData(self.preferred_mode))
        self._clear_thread()
        self._say("")
        self._fill_history()
        self.question.setFocus()

    def delete_conversation(self) -> None:
        t = self._ctx.t
        if self._conversation is None or self.busy:
            return
        if not confirm(self, t("assistant.delete"), t("assistant.delete_confirm")):
            return
        self.assistant.delete(self._conversation)
        self.new_conversation()

    def _on_scope(self, _index: int) -> None:
        if self._conversation is not None:
            self.assistant.set_scope(self._conversation, self.current_scope())

    def _on_mode(self, _index: int) -> None:
        if self._conversation is not None:
            self.assistant.set_mode(self._conversation, str(self.mode.currentData()))

    def _clear_thread(self) -> None:
        for view in self.messages:
            view.deleteLater()
        self.messages = []
        self._pending = None
        self.intro.setVisible(True)

    def _add_view(self, role: str) -> MessageView:
        view = MessageView(self._ctx, role)
        view.open_citation.connect(self.open_citation)
        self.thread_layout.insertWidget(self.thread_layout.count() - 1, view)
        self.messages.append(view)
        self.intro.setVisible(False)
        return view

    def _add_message(self, message: MessageInfo) -> MessageView:
        view = self._add_view(message.role)
        view.show_message(message)
        return view

    def _scroll_to_end(self) -> None:
        bar = self.thread_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _say(self, text: str, tone: str = "secondary") -> None:
        self.status.setText(text)
        self.status.setVisible(bool(text))
        set_tone(self.status, tone)

    # ------------------------------------------------------------------ questions

    def dictate(self) -> None:
        from aerostudy.ui.dictation import Dictation

        if self.busy:
            return
        dialog = Dictation(self, self._ctx)
        try:
            if dialog.exec() and dialog.text:
                draft = self.question.text()
                combined = draft + (" " if draft else "") + dialog.text
                if len(combined.encode("utf-16-le")) // 2 > self.question.maxLength():
                    self._say(self._ctx.t("voice.full"), "warning")
                    return
                self.question.setText(combined)
                self.question.setFocus()
        finally:
            dialog.deleteLater()

    def send(self) -> bool:
        text = self.question.text().strip()
        if not text:
            return False
        if self.ask(text):
            self.question.clear()
            return True
        return False

    def choose_online(self) -> None:
        text = self.question.text().strip()
        if self.busy or not text:
            self._say(self._ctx.t("online.needQuestion"), "warning")
            return
        dialog = RouteDialog(self, self._ctx)
        try:
            if (
                dialog.exec()
                and (route := dialog.route()) is not None
                and self.ask(text, route=route)
            ):
                self.online_draft = text
                self.question.clear()
        finally:
            dialog.deleteLater()

    def review_online(self, decision: Decision) -> None:
        try:
            if decision.cancel is not self._cancel or decision.cancel.cancelled:
                return
            dialog = ConsentDialog(self, self._ctx, decision.preview)
            try:
                accepted = dialog.exec()
                if (
                    accepted
                    and dialog.consent.isChecked()
                    and dialog.consent.isEnabled()
                    and not decision.cancel.cancelled
                ):
                    self.paid_active.emit(True)
                    decision.approved = True
            finally:
                dialog.deleteLater()
        finally:
            decision.ready.set()

    def ask(
        self, question: str, selection: Selection | None = None, *, route: Route | None = None
    ) -> bool:
        t = self._ctx.t
        if self.busy:
            return False
        ai = self._ctx.settings.settings.ai
        if route is None and not ai.chat_model:
            self._say(t("ai.error.no_model"), "warning")
            return False
        self._model = ai.chat_model
        self._options = chat_options(ai)
        self._embedder = self._ctx.search.embedder()  # None: keywords only
        if self._conversation is None:
            self._conversation = self.assistant.create(
                scope=self.current_scope(), mode_key=str(self.mode.currentData())
            )
        conversation = self._conversation
        profile = self.profile_summary() if route is None else ""
        spending = Spending(self._ctx.services.paths.data_dir)
        cancel = Cancellation()

        def run(_task: TaskContext) -> Reply:
            def permit(preview: Preview) -> bool:
                _task.check_cancelled()
                decision = Decision(preview, cancel)
                self.review_requested.emit(decision)
                while not decision.ready.wait(0.1):
                    _task.check_cancelled()
                    if cancel.cancelled:
                        raise TaskCancelledError()
                _task.check_cancelled()
                if not decision.approved or cancel.cancelled:
                    raise TaskCancelledError()
                return True

            online = None
            if route is not None:
                online = (route.provider(permit=permit, budget=spending), route.model)
            return self.assistant.ask(
                conversation,
                question,
                selection=selection,
                local_profile=profile,
                online=online,
                on_text=self._partial.emit,
                cancel=cancel,
            )

        shown = question if selection is None else f"{question}\n\n> {_short(selection.text, 300)}"
        user = self._add_view("user")
        user.set_text(shown)
        self._pending = self._add_view("assistant")
        self._pending.set_text(t("assistant.thinking"))
        self._say("")
        self._cancel = cancel
        self.dictate_button.hide()
        self.paid_button.hide()
        self.send_button.setVisible(False)
        self.stop_button.setVisible(True)
        self._task = self._ctx.services.tasks.submit(t("task.assistant"), run)
        self._scroll_to_end()
        return True

    def stop(self) -> bool:
        """Stop the answer being written (button or Esc). ``False`` if there is none."""
        if self._task is None:
            return False
        if self._cancel is not None:
            self._cancel.cancel()  # closes the connection at once
        self._task.cancel()
        return True

    def _show_partial(self, text: str) -> None:
        if self._task is not None and self._pending is not None and text:
            self._pending.set_text(text)
            self._scroll_to_end()

    def _on_task_finished(self, event: TaskFinished) -> None:
        if event.title in self._text_tasks and not self.busy:
            self.refresh()  # documents imported: the screen leaves its empty state
            return
        if self._task is None or event.task_id != self._task.task_id:
            return
        t = self._ctx.t
        handle = self._task
        self._task = None
        self._cancel = None
        self.paid_active.emit(False)
        self.dictate_button.show()
        self.paid_button.show()
        if (
            self.online_draft
            and event.state is not TaskState.SUCCEEDED
            and not self.question.text()
        ):
            self.question.setText(self.online_draft)
        self.online_draft = ""
        self.stop_button.setVisible(False)
        self.send_button.setVisible(True)
        if event.state is TaskState.SUCCEEDED:
            reply = handle.result()
            if reply.usage is not None:
                self.answer_measured.emit(reply.usage)
            if self._pending is not None:
                self._pending.deleteLater()
                self.messages.remove(self._pending)
            self._pending = None
            self._add_message(reply.message)
        else:
            # Stopped or failed: show what was stored (a stopped answer keeps its text).
            if self._conversation is not None:
                self.open_conversation(self._conversation)
            if event.state is TaskState.CANCELLED:
                self._say(t("assistant.flag.stopped"))
            else:
                self._say(t(event.message_key or "ai.error.failed", **dict(event.params)), "danger")
        self._fill_history()
        self._scroll_to_end()
        self.question.setFocus()

    # ------------------------------------------------------------------ sources

    def open_citation(self, citation: Citation) -> bool:
        """Show the cited page in the preview on the left."""
        library = self._ctx.services.library
        document = library.document(citation.document_id)
        if document is None:
            self._say(self._ctx.t("assistant.source_gone"), "warning")
            return False
        if self._preview_document != document.id:
            self.preview.show_document(
                document, library.stored_path(document.id), library.units(document.id)
            )
            self._preview_document = document.id
        self.preview_title.setText(document.title)
        self.preview_hint.setVisible(False)
        self.preview.setVisible(True)
        self.preview.show_unit(citation.unit_kind, citation.unit_ref)
        return True

    def explain_area(self, page: int, area: Rect) -> bool:
        """« Expliquer la sélection »: the text under the area becomes passage 1."""
        t = self._ctx.t
        self.preview.highlight_button.setChecked(False)
        if self._preview_document is None or self.busy:
            return False
        try:
            stored = self._ctx.services.library.stored_path(self._preview_document)
            quote = select_text(stored, page, area).quote.strip()
        except (OSError, ValueError, KeyError, RuntimeError):
            _log.exception("Could not read the selected area of page %d", page)
            quote = ""
        if not quote:
            self._say(t("assistant.no_text_area"), "warning")
            return False
        selection = Selection(self._preview_document, "page", str(page + 1), quote)
        return self.ask(t("assistant.explain_question"), selection)
