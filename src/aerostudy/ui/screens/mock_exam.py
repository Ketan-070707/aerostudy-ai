"""Past paper review and timed practice with transactional autosave."""

import time
from dataclasses import replace

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.ai.local import is_local_url
from aerostudy.ai.providers.base import Cancellation
from aerostudy.ai.providers.ollama import chat_options
from aerostudy.core.errors import AeroStudyError, DatabaseError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.exams.analysis import instructions
from aerostudy.exams.papers import (
    KINDS,
    Attempt,
    Item,
    PaperError,
    Papers,
    Question,
    parse_analysis,
    prepare,
)
from aerostudy.ui.components import plain_label, primary_button, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.exam_review import ExamReviewPanel

FIELDS = ("section", "topic", "points", "minutes", "method", "question", "key", "choices")


def combo() -> QComboBox:
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(7)
    return box


class MockExam(QWidget):
    streamed = Signal(str)

    def __init__(self, ctx: UiContext):
        super().__init__()
        self.ctx = ctx
        self.store = Papers(ctx.services.database.db)
        self.run: Attempt | None = None
        self.job: TaskHandle[list[Item] | list[Question]] | None = None
        self.cancel = Cancellation()
        self.pending_title = ""
        self.loading = False
        self.loaded_index = 0
        self.dirty = False
        self.failed = False
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.root.addWidget(self.tabs)
        self.setup = QWidget()
        self.paper = QWidget()
        t = ctx.t
        self.tabs.addTab(self.setup, t("exam.analysis"))
        self.tabs.addTab(self.paper, t("exam.paper"))
        self.review = ExamReviewPanel(ctx)
        self.tabs.addTab(self.review, t("exam.review"))
        self.tabs.setTabEnabled(2, False)
        self.note = plain_label()
        self.note.setWordWrap(True)
        self.root.addWidget(self.note)
        self.stop = secondary_button(t("flash.stop"), self.abort)
        self.stop.hide()
        self.root.addWidget(self.stop)
        self.build_setup()
        self.build_paper()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_time)
        self.timer.start(500)
        self.streamed.connect(self.progress)
        ctx.events.task_finished.connect(self.finished)
        ctx.theme.changed.connect(self.colors)
        self.colors()

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("exam.title"), self.ctx.t("exam.sub")

    def build_setup(self) -> None:
        t = self.ctx.t
        box = QVBoxLayout(self.setup)
        row = QHBoxLayout()
        self.documents = combo()
        self.solutions = combo()
        row.addWidget(self.documents, 2)
        row.addWidget(self.solutions, 2)
        self.analyse = secondary_button(t("exam.analyse"), self.suggest)
        row.addWidget(self.analyse)
        box.addLayout(row)
        self.info = plain_label()
        self.info.setWordWrap(True)
        box.addWidget(self.info)
        self.extract = QPlainTextEdit()
        self.extract.setObjectName("PreviewText")
        self.extract.setReadOnly(True)
        self.extract.setMaximumHeight(90)
        box.addWidget(self.extract)
        self.table = QTableWidget(0, len(FIELDS))
        self.table.setHorizontalHeaderLabels([t("exam." + f) for f in FIELDS])
        for i, width in enumerate((140, 180, 65, 75, 170, 215, 155, 165)):
            self.table.setColumnWidth(i, width)
        self.table.verticalHeader().setDefaultSectionSize(40)
        box.addWidget(self.table, 2)
        actions = QHBoxLayout()
        self.add = secondary_button(t("exam.add"), self.add_row)
        self.remove = secondary_button(t("exam.remove"), self.remove_row)
        self.confirm = secondary_button(t("exam.save"), self.save_analysis)
        self.seed = QSpinBox()
        self.seed.setRange(0, 999999)
        self.seed.setValue(1)
        self.begin = primary_button(t("exam.begin"), self.start)
        for widget in (
            self.add,
            self.remove,
            self.confirm,
            plain_label(t("exo.seed")),
            self.seed,
            self.begin,
        ):
            actions.addWidget(widget)
        box.addLayout(actions)
        self.summary = plain_label()
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        self.details = QPlainTextEdit()
        self.details.setObjectName("PreviewText")
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(82)
        box.addWidget(self.details)
        self.documents.currentIndexChanged.connect(self.load_doc)
        self.solutions.currentIndexChanged.connect(self.show_extract)
        self.table.itemChanged.connect(self.edited)

    def colors(self) -> None:
        t = self.ctx.theme.tokens
        for editor in self.findChildren(QPlainTextEdit):
            editor.setStyleSheet(
                f"QPlainTextEdit {{background:{t.bg_card};color:{t.text_primary};"
                f"border:1px solid {t.border};padding:8px;border-radius:6px}}"
                f"QPlainTextEdit:focus {{border:1px solid {t.text_primary}}}"
            )
        self.table.setStyleSheet(
            f"QTableWidget {{background:{t.bg_card};color:{t.text_primary};"
            f"gridline-color:{t.border};"
            f"selection-background-color:{t.bg_hover};selection-color:{t.text_primary}}} "
            f"QHeaderView::section {{background:{t.bg_elevated};color:{t.text_primary};"
            f"padding:5px;border:0}}"
        )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        if self.job:
            return
        if not self.documents.count() or not self.dirty:
            previous = self.documents.currentData()
            for box in (self.documents, self.solutions):
                box.blockSignals(True)
                box.clear()
            self.documents.addItem(self.ctx.t("exam.manual"))
            self.solutions.addItem(self.ctx.t("exam.none"))
            for doc in self.ctx.services.library.documents():
                if doc.doc_type in ("exam", "solution"):
                    box = self.documents if doc.doc_type == "exam" else self.solutions
                    box.addItem(f"{doc.title} · v{doc.version}", (doc.id, doc.sha256))
            self.documents.setCurrentIndex(max(0, self.documents.findData(previous)))
            for box in (self.documents, self.solutions):
                box.blockSignals(False)
            self.load_doc()
        if self.run is None:
            self.run = self.store.latest()
            if self.run:
                self.show_question()
                self.tabs.setCurrentIndex(2 if self.run.closed else 1)
        self.refresh_time()

    def edited(self) -> None:
        self.dirty = True

    def load_doc(self) -> None:
        if (
            self.dirty
            and QMessageBox.question(
                self,
                self.ctx.t("exam.title"),
                self.ctx.t("exam.replace"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            self.documents.blockSignals(True)
            self.documents.setCurrentIndex(self.loaded_index)
            self.documents.blockSignals(False)
            return
        self.loaded_index = self.documents.currentIndex()
        doc = self.documents.currentData()
        self.confirm.setEnabled(bool(doc))
        self.show_extract()
        self.populate(self.store.analysis(doc[1]) if doc else [])
        self.dirty = False
        self.statistics()

    def excerpt(self, box: QComboBox, size: int) -> str:
        data = box.currentData()
        if not data:
            return ""
        return "\n".join(u.text for u in self.ctx.services.library.units(data[0]))[:size]

    def show_extract(self) -> None:
        paper = self.excerpt(self.documents, 4000)
        self.extract.setPlainText(paper + "\n" + self.excerpt(self.solutions, 1500))
        self.extract.setVisible(bool(self.documents.currentData()))
        self.info.setText(self.ctx.t("exam.limit" if paper else "exam.empty"))
        self.analyse.setEnabled(bool(paper.strip()))

    def populate(self, rows: list[Item]) -> None:
        self.table.setRowCount(0)
        if not rows:
            self.add_row()
        for row in rows:
            self.add_row(row)

    def add_row(self, item: Item | None = None) -> None:
        t = self.ctx.t
        item = item or Item(t("exam.custom"), "moment", 2, 5, t("exo.moment_hint"))
        n = self.table.rowCount()
        self.table.insertRow(n)
        for col, name in enumerate(FIELDS):
            if name == "topic":
                box = combo()
                box.addItems([t("exo." + topic) for topic in KINDS])
                box.setCurrentIndex(KINDS.index(item.topic))
                box.currentIndexChanged.connect(self.change_topic)
                self.table.setCellWidget(n, col, box)
            else:
                self.table.setItem(n, col, QTableWidgetItem(str(getattr(item, name))))
        self.table.setCurrentCell(n, 0)

    def change_topic(self, index: int) -> None:
        self.edited()
        for row in range(self.table.rowCount()):
            if self.table.cellWidget(row, 1) is self.sender():
                method = self.table.item(row, 4)
                defaults = [self.ctx.t("exo." + key + "_hint") for key in KINDS[:-2]]
                if method and method.text() in [*defaults, ""]:
                    method.setText(defaults[index] if index < len(defaults) else "")
                break

    def remove_row(self) -> None:
        self.table.removeRow(self.table.currentRow())
        self.edited()

    def rows(self) -> list[Item]:
        result: list[Item] = []
        for n in range(self.table.rowCount()):
            cells = [
                cell.text().strip() if (cell := self.table.item(n, j)) is not None else ""
                for j in range(len(FIELDS))
            ]
            box = self.table.cellWidget(n, 1)
            assert isinstance(box, QComboBox)
            try:
                item = Item(
                    cells[0],
                    KINDS[box.currentIndex()],
                    float(cells[2].replace(",", ".")),
                    int(cells[3]),
                    cells[4],
                    cells[5],
                    cells[6],
                    cells[7],
                )
                item.validate()
            except (ValueError, PaperError) as exc:
                self.table.setCurrentCell(n, 0)
                raise PaperError() from exc
            result.append(item)
        if not 1 <= len(result) <= 60:
            raise PaperError()
        return result

    def save_analysis(self) -> None:
        doc = self.documents.currentData()
        if doc:
            try:
                self.store.save_analysis(doc[1], self.documents.currentText(), self.rows())
                self.dirty = False
                self.note.setText(self.ctx.t("exam.saved"))
                self.statistics()
            except AeroStudyError as exc:
                self.error(exc)

    def statistics(self) -> None:
        report = self.store.summary(
            {self.documents.itemData(i)[1] for i in range(1, self.documents.count())}
        )
        t = self.ctx.t
        self.summary.setText(t("exam.stats", count=report.count))
        lines = [
            f"{label} · {count}/{report.count} · {report.points[label]:g} pts"
            for label, count in report.sections.items()
        ]
        lines.extend(f"{t('exo.' + k)} · {v}/{report.count}" for k, v in report.frequency.items())
        lines.extend(
            t("exam.occurrences", label=k, count=v) for k, v in report.methods.most_common()
        )
        self.details.setPlainText("\n".join(lines))
        self.details.setVisible(bool(lines))

    def error(self, exc: AeroStudyError) -> None:
        self.note.setText(
            self.ctx.t("exam.failed" if isinstance(exc, DatabaseError) else exc.message_key)
        )

    def busy(self, value: bool) -> None:
        self.setup.setEnabled(not value)
        self.review.setEnabled(not value)
        self.stop.setVisible(value)
        if value:
            self.note.setText(self.ctx.t("exo.busy"))

    def progress(self, text: str) -> None:
        if self.job:
            self.note.setText(self.ctx.t("flash.loading") + " " + text[-80:].replace("\n", " "))

    def abort(self) -> None:
        if self.job:
            self.cancel.cancel()
            self.job.cancel()

    def suggest(self) -> None:
        services = self.ctx.services
        settings = services.config.settings
        ai = settings.ai
        if not ai.chat_model or not is_local_url(ai.ollama_url):
            self.note.setText(self.ctx.t("flash.local"))
            return
        if (
            self.dirty
            and QMessageBox.question(self, self.ctx.t("exam.title"), self.ctx.t("exam.replace"))
            != QMessageBox.StandardButton.Yes
        ):
            return
        provider = services.ollama
        cancel = self.cancel = Cancellation()
        messages = instructions(
            self.excerpt(self.documents, 4000),
            self.excerpt(self.solutions, 1500),
            settings.general.language,
        )
        emit = self.streamed.emit

        def work(task: TaskContext) -> list[Item] | list[Question]:
            task.check_cancelled()
            reply = provider.chat(
                ai.chat_model,
                messages,
                options=replace(chat_options(ai), think=False, num_predict=1300, temperature=0.1),
                on_text=emit,
                cancel=cancel,
            )
            task.check_cancelled()
            try:
                return parse_analysis(reply.text)
            except PaperError as exc:
                raise PaperError(message_key="exam.model_error") from exc

        self.busy(True)
        self.job = services.tasks.submit(self.ctx.t("exam.analyse"), work)

    def start(self) -> None:
        if self.review.job:
            self.note.setText(self.ctx.t("exam.loading"))
            return
        if self.run and not self.run.closed:
            self.tabs.setCurrentIndex(1)
            self.note.setText(self.ctx.t("exam.active"))
            return
        try:
            rows = self.rows()
        except PaperError as exc:
            self.error(exc)
            return
        if self.documents.currentData() and self.dirty:
            self.note.setText(self.ctx.t("exam.warning"))
            return
        seed = self.seed.value()
        self.pending_title = self.documents.currentText()

        def work(task: TaskContext) -> list[Item] | list[Question]:
            task.check_cancelled()
            return prepare(rows, seed)

        self.busy(True)
        self.job = self.ctx.services.tasks.submit(self.ctx.t("exam.begin"), work)

    def finished(self, event: TaskFinished) -> None:
        if self.job is None or self.job.task_id != event.task_id:
            return
        job, self.job = self.job, None
        self.busy(False)
        self.note.clear()
        if event.state != TaskState.SUCCEEDED:
            if event.state != TaskState.CANCELLED:
                self.note.setText(
                    self.ctx.t(event.message_key or "error.generic", **dict(event.params))
                )
            return
        rows = job.result()
        if isinstance(rows[0], Item):
            self.populate([item for item in rows if isinstance(item, Item)])
            self.note.setText(self.ctx.t("exam.warning"))
            return
        try:
            self.run = self.store.start(
                self.pending_title, [q for q in rows if isinstance(q, Question)], int(time.time())
            )
        except AeroStudyError as exc:
            self.error(exc)
            return
        self.show_question()
        self.tabs.setCurrentIndex(1)

    def build_paper(self) -> None:
        t = self.ctx.t
        self.sheet = QVBoxLayout(self.paper)
        self.title = plain_label(t("exam.intro"))
        self.title.setObjectName("CardTitle")
        self.sheet.addWidget(self.title)
        self.clock = plain_label()
        self.clock.setObjectName("ScreenTitle")
        self.sheet.addWidget(self.clock)
        self.position = plain_label()
        self.sheet.addWidget(self.position)
        self.prompt = plain_label()
        self.prompt.setObjectName("CardTitle")
        self.prompt.setWordWrap(True)
        self.sheet.addWidget(self.prompt)
        self.options = combo()
        self.options.setPlaceholderText(t("exo.choose"))
        self.options.hide()
        self.sheet.addWidget(self.options)
        self.answer = QPlainTextEdit()
        self.answer.setObjectName("PreviewText")
        self.answer.setPlaceholderText(t("exo.response"))
        self.answer.setReadOnly(True)
        self.sheet.addWidget(self.answer, 1)
        self.sheet.addStretch()
        row = QHBoxLayout()
        self.previous = secondary_button(t("exam.previous"), lambda: self.navigate(-1))
        self.next_button = secondary_button(t("exam.next"), lambda: self.navigate(1))
        self.submit = primary_button(t("exam.finish"), self.request_finish)
        for button in (self.previous, self.next_button, self.submit):
            row.addWidget(button)
            button.setEnabled(False)
        self.sheet.addLayout(row)
        self.options.currentIndexChanged.connect(self.save_answer)
        self.answer.textChanged.connect(self.save_answer)

    def save_answer(self) -> None:
        run = self.run
        if not run or run.closed or self.loading:
            return
        now = int(time.time())
        if run.remaining(now) == 0:
            self.refresh_time()
            return
        value = (
            self.options.currentText()
            if run.items[run.index].item.topic == "mc"
            else self.answer.toPlainText()
        )
        try:
            self.store.change(run, now, answer=value)
            self.note.setText(self.ctx.t("exam.written"))
            self.failed = False
        except AeroStudyError as exc:
            self.failed = True
            self.error(exc)

    def navigate(self, step: int) -> None:
        run = self.run
        if not run:
            return
        if self.failed:
            self.save_answer()
            if self.failed:
                return
        pos = run.index + step
        if not 0 <= pos < len(run.items):
            return
        if run.closed:
            run.index = pos
        else:
            try:
                self.store.change(run, int(time.time()), index=pos)
            except AeroStudyError as exc:
                self.error(exc)
                return
        self.note.clear()
        self.show_question()

    def request_finish(self) -> None:
        t = self.ctx.t
        if (
            QMessageBox.question(
                self,
                t("exam.title"),
                t("exam.confirm"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            if self.failed:
                self.save_answer()
            if not self.failed:
                self.close_paper()

    def close_paper(self) -> None:
        if self.run and not self.run.closed:
            try:
                self.store.change(self.run, int(time.time()), finish=True)
            except AeroStudyError as exc:
                self.error(exc)
                return
            self.note.clear()
            self.show_question()
            self.tabs.setCurrentIndex(2)

    def refresh_time(self) -> None:
        run = self.run
        if not run:
            return
        if run.closed:
            self.clock.setText(self.ctx.t("exam.closed"))
            return
        remaining = run.remaining(int(time.time()))
        if remaining <= 0:
            self.close_paper()
            return
        minutes, seconds = divmod(remaining, 60)
        self.clock.setText(self.ctx.t("exam.countdown", clock=f"{minutes:02d}:{seconds:02d}"))

    def show_question(self) -> None:
        run = self.run
        if not run:
            return
        self.tabs.setTabEnabled(0, run.closed)
        self.tabs.setTabEnabled(2, run.closed)
        if run.closed and self.review.history.itemData(0) != run.id:
            self.review.refresh()
        self.loading = True
        q = run.items[run.index]
        item = q.item
        value = run.answers[run.index]
        t = self.ctx.t
        self.title.setText(
            run.title
            + " · "
            + t(
                "exam.duration",
                points=sum(x.item.points for x in run.items),
                minutes=sum(x.item.minutes for x in run.items),
            )
        )
        self.position.setText(
            t(
                "exam.progress",
                index=run.index + 1,
                total=len(run.items),
                chapter=item.section,
                points=item.points,
                minutes=item.minutes,
            )
        )
        self.prompt.setText(
            t("exo." + item.topic + "_q", **q.exercise.params) if q.exercise else item.question
        )
        self.answer.setVisible(item.topic != "mc")
        self.answer.setReadOnly(run.closed)
        self.answer.setPlainText(value)
        self.options.setVisible(item.topic == "mc")
        self.options.setEnabled(not run.closed)
        self.options.clear()
        if item.topic == "mc":
            self.options.addItems(item.options())
            self.options.setCurrentIndex(self.options.findText(value))
        self.previous.setEnabled(run.index > 0)
        self.next_button.setEnabled(run.index + 1 < len(run.items))
        self.submit.setEnabled(not run.closed)
        self.loading = False
        self.refresh_time()
