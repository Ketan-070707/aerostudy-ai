"""Local study sheet workspace with linked excerpts and live Markdown preview."""

import logging
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QHideEvent, QPen, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QDialog,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QPlainTextEdit,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.errors import DatabaseError
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.documents.library import UnitInfo
from aerostudy.revision.sheets import KINDS, Sheets, Source, compose, outline
from aerostudy.ui.components import plain_label, plain_tip, primary_button, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.math_view import (
    MathViewLike,
    answer_html,
    has_math,
    make_math_view,
    math_available,
)
from aerostudy.ui.screens.sheet_export import SheetExport

if TYPE_CHECKING:
    from PySide6.QtTextToSpeech import QTextToSpeech

_log = logging.getLogger(__name__)


def _combo() -> QComboBox:
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(8)
    return box


class SheetsScreen(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        t = ctx.t
        self.store = Sheets(ctx.services.database.db)
        self.current: int | None = None
        self.units: list[UnitInfo] = []
        self.ref = ""
        self.task: TaskHandle[str] | None = None
        self.math: QWidget | None = None
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(10)
        self.toolbar = QHBoxLayout()
        self.saved = _combo()
        self.new = secondary_button(t("sheets.new"), self.blank)
        self.save = primary_button(t("sheets.save"), self.persist)
        self.toolbar.addWidget(self.saved, 1)
        self.toolbar.addWidget(self.new)
        self.toolbar.addWidget(self.save)
        self.output = SheetExport(self)
        self.export_row = QHBoxLayout()
        self.export_row.addWidget(self.output)
        self.speaker: QTextToSpeech | None = None
        self.read = secondary_button(t("voice.read"), self.toggle_reading)
        self.read.setToolTip(t("voice.tip"))
        self.read.setEnabled(False)
        self.export_row.addWidget(self.read)
        self.listener: QDialog | None = None
        self.interrupt = secondary_button(t("voice.interrupt"), self.read_with_mic)
        self.interrupt.setEnabled(False)
        self.export_row.addWidget(self.interrupt)
        self.rows = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.rows.addLayout(self.toolbar, 1)
        self.rows.addLayout(self.export_row)
        self.root.addLayout(self.rows)
        self.filters = QWidget()
        row = QHBoxLayout(self.filters)
        row.setContentsMargins(0, 0, 0, 0)
        self.documents = _combo()
        self.scope = _combo()
        self.scope.addItems([t("sheets." + s) for s in ("document", "chapter", "selection")])
        self.where = _combo()
        self.kind = _combo()
        self.kind.addItems([t("sheets." + k) for k in KINDS])
        self.generate = secondary_button(t("sheets.generate"), self.start)
        for widget in (self.documents, self.scope, self.where, self.kind):
            row.addWidget(widget, 1)
        row.addWidget(self.generate)
        self.root.addWidget(self.filters)
        self.stop = secondary_button(t("sheets.cancel"), self.cancel)
        self.stop.hide()
        self.root.addWidget(self.stop)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setObjectName("PreviewText")
        self.raw.setMaximumHeight(105)
        self.raw.hide()
        self.root.addWidget(self.raw)
        self.hint = plain_label()
        self.hint.setWordWrap(True)
        self.root.addWidget(self.hint)
        center = QHBoxLayout()
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("PreviewText")
        self.editor.setPlaceholderText(t("sheets.editor"))
        center.addWidget(self.editor, 1)
        self.tabs = QTabWidget()
        self.stack = QStackedWidget()
        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.setObjectName("PreviewText")
        self.stack.addWidget(self.text)
        self.tabs.addTab(self.stack, t("sheets.preview"))
        self.scene = QGraphicsScene(self)
        self.diagram = QGraphicsView(self.scene)
        self.tabs.addTab(self.diagram, t("sheets.map"))
        center.addWidget(self.tabs, 1)
        self.root.addLayout(center, 1)
        self.status = plain_label()
        self.status.setWordWrap(True)
        self.root.addWidget(self.status)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.refresh)
        self.editor.textChanged.connect(self.changed)
        self.editor.textChanged.connect(self.reset_reading)
        self.documents.currentIndexChanged.connect(self.load_doc)
        self.where.currentIndexChanged.connect(self.update_raw)
        self.scope.currentIndexChanged.connect(self.scope_changed)
        self.kind.currentIndexChanged.connect(self.help_text)
        self.saved.currentIndexChanged.connect(self.load_sheet)
        self.tabs.currentChanged.connect(self.refresh)
        ctx.theme.changed.connect(self.refresh)
        ctx.events.task_finished.connect(self.finished)
        self.reload_list()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self.stop_reading()
        super().hideEvent(event)

    def reset_reading(self) -> None:
        self.stop_reading()
        enabled = bool(self.editor.toPlainText().strip())
        self.read.setEnabled(enabled)
        self.interrupt.setEnabled(enabled and self.speaker is None)

    def read_with_mic(self) -> None:
        from aerostudy.ui.dictation import Interruption

        if self.speaker or self.listener:
            return
        dialog = Interruption(self, self.ctx)
        self.listener = dialog

        def start() -> None:
            self.toggle_reading()
            if self.speaker is None:
                dialog.reject()

        dialog.listening.connect(start)

        def failed() -> None:
            self.stop_reading()
            self.status.setText(dialog.status.text())

        dialog.failed.connect(failed)
        try:
            dialog.exec()
        finally:
            self.listener = None
            self.stop_reading()
            dialog.deleteLater()

    def stop_reading(self) -> bool:
        if self.speaker is None:
            return False
        engine, self.speaker = self.speaker, None
        self.read.setText(self.ctx.t("voice.read"))
        self.interrupt.setEnabled(bool(self.editor.toPlainText().strip()))
        if self.listener is not None:
            self.listener.reject()
        engine.stop()
        engine.deleteLater()
        return True

    def toggle_reading(self) -> None:
        if self.stop_reading():
            return
        text = self.editor.toPlainText().strip()
        if not text:
            return
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            if "winrt" not in QTextToSpeech.availableEngines():
                self.voice_failed()
                return
            engine = QTextToSpeech("winrt", self)
            self.speaker = engine
            if engine.state() != QTextToSpeech.State.Ready:
                self.voice_failed()
                return

            def update(state: QTextToSpeech.State) -> None:
                if self.speaker is not engine:
                    return
                if state == QTextToSpeech.State.Error:
                    self.voice_failed()
                elif state == QTextToSpeech.State.Ready:
                    self.stop_reading()

            engine.stateChanged.connect(update)
            self.interrupt.setEnabled(False)
            self.read.setText(self.ctx.t("voice.stop"))
            self.status.clear()
            engine.say(text)
        except (ImportError, RuntimeError, OSError):
            self.voice_failed()

    def voice_failed(self) -> None:
        _log.warning("Windows speech synthesis unavailable")
        self.stop_reading()
        self.status.setText(self.ctx.t("voice.error"))

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("sheets.title"), self.ctx.t("sheets.sub")

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        width = self.toolbar.minimumSize().width() + self.export_row.minimumSize().width()
        self.rows.setDirection(
            QBoxLayout.Direction.TopToBottom
            if self.contentsRect().width() < width + self.rows.spacing()
            else QBoxLayout.Direction.LeftToRight
        )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        if self.task:
            return
        previous = self.documents.currentData()
        self.documents.blockSignals(True)
        self.documents.clear()
        for doc in self.ctx.services.library.documents():
            self.documents.addItem(f"{doc.title} · v{doc.version}", doc.id)
        self.documents.setCurrentIndex(max(0, self.documents.findData(previous)))
        self.documents.blockSignals(False)
        self.load_doc()
        self.refresh()

    def load_doc(self) -> None:
        doc_id = self.documents.currentData()
        self.units = self.ctx.services.library.units(doc_id) if doc_id else []
        self.ref = f"{self.documents.currentText()} (#{doc_id})"
        self.scope_changed()

    def scope_changed(self) -> None:
        scope = self.scope.currentIndex()
        self.where.blockSignals(True)
        self.where.clear()
        self.where.setVisible(scope != 0)
        if scope == 1:
            self.where.addItems(list(dict.fromkeys(u.chapter for u in self.units if u.chapter)))
        elif scope == 2:
            for i, unit in enumerate(self.units):
                if unit.text.strip():
                    self.where.addItem(self.ctx.t("library.unit." + unit.kind, ref=unit.ref), i)
        self.where.blockSignals(False)
        self.raw.setVisible(scope == 2)
        self.generate.setEnabled(bool(self.units) and (scope == 0 or self.where.count() > 0))
        self.update_raw()
        self.help_text()

    def update_raw(self) -> None:
        i = self.where.currentData()
        self.raw.setPlainText(self.units[i].text if isinstance(i, int) else "")

    def help_text(self) -> None:
        key = {"examples": "example_help", "conversions": "unit_help"}.get(
            KINDS[self.kind.currentIndex()], "help"
        )
        if not self.units:
            key = "empty"
        elif self.scope.currentIndex() == 2:
            key = "raw"
        elif self.scope.currentIndex() == 1 and self.where.count() == 0:
            key = "no_chapter"
        self.hint.setText(self.ctx.t("sheets." + key))

    def reload_list(self) -> None:
        self.saved.blockSignals(True)
        self.saved.clear()
        self.saved.addItem(self.ctx.t("sheets.draft"))
        for key, title in self.store.listing():
            self.saved.addItem(title, key)
        self.saved.setCurrentIndex(self.saved.findData(self.current) if self.current else 0)
        self.saved.blockSignals(False)

    def changed(self) -> None:
        self.delay.start(250)
        if self.editor.document().isModified():
            self.status.setText(self.ctx.t("sheets.unsaved"))

    def persist(self) -> bool:
        text = self.editor.toPlainText()
        if not text.strip():
            return True
        title = text.strip().splitlines()[0].lstrip("# ").strip()[:100] or self.ctx.t(
            "sheets.draft"
        )
        try:
            self.current = self.store.save(self.current, title, text)
        except DatabaseError:
            self.status.setText(self.ctx.t("sheets.error"))
            return False
        self.editor.document().setModified(False)
        self.reload_list()
        self.status.setText(self.ctx.t("sheets.saved"))
        return True

    def preserve(self) -> bool:
        if self.task:
            self.cancel()
        return not self.editor.document().isModified() or self.persist()

    def replace_body(self, key: int | None, text: str) -> None:
        self.current = key
        self.editor.setPlainText(text)
        self.editor.document().setModified(key is None and bool(text))
        self.status.setText(self.ctx.t("sheets.unsaved") if key is None and text else "")
        self.reload_list()
        self.tabs.setCurrentIndex(0)
        self.refresh()

    def blank(self) -> None:
        if self.preserve():
            self.replace_body(None, "")

    def load_sheet(self) -> None:
        key = self.saved.currentData()
        if self.preserve():
            self.replace_body(key, self.store.read(key) if key else "")
        else:
            self.reload_list()

    def start(self) -> None:
        if self.task is not None or not self.preserve():
            return
        scope = self.scope.currentIndex()
        sources: list[Source] = []
        for i, unit in enumerate(self.units):
            if scope == 1 and unit.chapter != self.where.currentText():
                continue
            if scope == 2 and i != self.where.currentData():
                continue
            text = self.raw.textCursor().selection().toPlainText() if scope == 2 else unit.text
            if text.strip():
                ref = self.ref + " · " + self.ctx.t("library.unit." + unit.kind, ref=unit.ref)
                page = unit.ref if unit.kind == "page" and scope != 2 else None
                sources.append(Source(ref, unit.chapter or "", text, page=page))
        kind = KINDS[self.kind.currentIndex()]
        title = self.kind.currentText() + " · " + self.documents.currentText()
        label = self.ctx.t("sheets.source")

        def work(task: TaskContext) -> str:
            return compose(kind, sources, title, label, task.check_cancelled)

        self.busy(True)
        self.status.setText(self.ctx.t("sheets.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("sheets.generate"), work)

    def busy(self, value: bool) -> None:
        self.stop.setVisible(value)
        for widget in (self.editor, self.new, self.save, self.saved, self.filters, self.raw):
            widget.setEnabled(not value)

    def cancel(self) -> None:
        if self.task:
            self.task.cancel()

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        self.busy(False)
        if event.state == TaskState.CANCELLED:
            self.status.clear()
        elif event.state != TaskState.SUCCEEDED:
            self.status.setText(
                self.ctx.t(event.message_key or "error.generic", **dict(event.params))
            )
        elif not job.result():
            self.status.setText(self.ctx.t("sheets.missing"))
        elif len(job.result()) > 100000:
            self.status.setText(self.ctx.t("sheets.large"))
        else:
            self.replace_body(None, job.result())

    def refresh(self) -> None:
        if not self.isVisible():
            return
        self.delay.stop()
        text = self.editor.toPlainText()
        tokens = self.ctx.theme.tokens
        if self.tabs.currentIndex() == 1:
            self.draw_map(text)
            return
        if len(text) > 100000:
            self.stack.setCurrentIndex(0)
            self.text.setPlainText(self.ctx.t("sheets.large"))
        elif has_math(text) and math_available():
            if self.math is None:
                self.math = make_math_view(self)
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setWidget(self.math)
                self.stack.addWidget(scroll)
            self.stack.setCurrentIndex(1)
            cast("MathViewLike", self.math).show_answer(text, tokens)
        else:
            self.stack.setCurrentIndex(0)
            self.text.setHtml(
                answer_html(text, tokens)
                .split('<div id="answer">', 1)[1]
                .split("</div></body>", 1)[0]
                if not has_math(text)
                else ""
            )
            if has_math(text):
                self.text.setPlainText(text)

    def draw_map(self, text: str) -> None:
        scene = self.scene
        scene.clear()
        t = self.ctx.theme.tokens
        scene.setBackgroundBrush(QBrush(QColor(t.bg_card)))
        coords: list[tuple[int, int]] = []
        nodes = outline(text) if len(text) <= 100000 else []
        if len(text) > 100000:
            scene.addText(self.ctx.t("sheets.large")).setDefaultTextColor(QColor(t.text_primary))
            scene.setSceneRect(scene.itemsBoundingRect())
            return
        if not nodes:
            scene.addText(self.ctx.t("sheets.outline")).setDefaultTextColor(QColor(t.text_primary))
        for index, (parent, name) in enumerate(nodes):
            x = 0 if parent < 0 else coords[parent][0] + 36
            y = index * 58
            if parent >= 0:
                py = coords[parent][1]
                pen = QPen(QColor(t.border), 2)
                scene.addLine(x - 18, py + 42, x - 18, y + 21, pen)
                scene.addLine(x - 18, y + 21, x, y + 21, pen)
            color = t.accent if parent < 0 else t.border
            scene.addRect(x, y, 295, 42, QPen(QColor(color)), QBrush(QColor(t.bg_elevated)))
            item = scene.addSimpleText(
                QFontMetrics(self.font()).elidedText(name, Qt.TextElideMode.ElideRight, 260)
            )
            item.setBrush(QBrush(QColor(t.text_primary)))
            item.setPos(x + 12, y + 10)
            item.setToolTip(plain_tip(name))
            coords.append((x, y))
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-12, -12, 12, 12))
