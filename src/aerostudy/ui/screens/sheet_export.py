"""Asynchronous document export using the same offline KaTeX page as the editor."""

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QByteArray, QMarginsF, QTimer
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.revision.exports import word_bytes, write_new
from aerostudy.ui.components import secondary_button
from aerostudy.ui.math_view import MathViewLike, make_math_view, math_available
from aerostudy.ui.theme import LIGHT

if TYPE_CHECKING:
    from PySide6.QtWebEngineWidgets import QWebEngineView

    from aerostudy.ui.screens.sheets import SheetsScreen

_log = logging.getLogger(__name__)

PRINT_STYLE = """
@page {
 size: A4;
 margin: 20mm 18mm 19mm;
 @top-left {content: "AEROSTUDY"; font: bold 10pt Arial; color:#215ac1; letter-spacing:2px}
 @bottom-right {content: counter(page) " / " counter(pages); font: 10pt Arial; color:#334963}
}
@media print {
 html,body,#answer {overflow:visible!important; height:auto!important;display:block!important;
 font:11pt/1.5 "Segoe UI",sans-serif; color:#16293e; background:white;
 -webkit-print-color-adjust:exact;overflow-wrap:anywhere}
 h1,h2,h3,h4 {break-after:avoid; margin:12pt 0 5pt!important;line-height:1.2}
 h1 {margin-top:0!important; color:#163669;border-bottom:2px solid #2966c6;padding-bottom:10pt}
 h2 {color:#265698;font-size:15pt}
 h3 {color:#294464;font-size:12pt}
 h1 span,h2 span,h3 span {font-size:inherit!important}
 p {orphans:3;widows:3;margin:0 0 7pt}
 table {border-collapse:collapse;width:100%;margin:12pt 0}
 td,th {border:1px solid #ccd8e7;padding:6pt}
 tr:first-child {background:#e8f0fa}
 tr,li,blockquote,.display,.katex-display {break-inside:avoid}
 h3+p:has(+p .display) {break-after:avoid}
 .display,blockquote {display:block;background:#f0f5fc;border-left:3px solid #3068be;
 padding:7pt 10pt;margin:6pt 0 11pt}
 .katex-display {overflow:visible!important;margin:2pt 0}
}
"""


class SheetExport(QWidget):
    def __init__(self, screen: "SheetsScreen") -> None:
        super().__init__(screen)
        self.workspace = screen
        self.ctx = screen.ctx
        self.job: TaskHandle[None] | None = None
        self.browser: QWebEngineView | None = None
        self.path = Path()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timeout)
        self.ctx.events.task_finished.connect(self.finished)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.format_box = QComboBox()
        self.format_box.addItems(["PDF", "Word", "Markdown"])
        self.format_box.setItemData(1, self.ctx.t("sheets.word_note"), 3)
        row.addWidget(self.format_box)
        self.button = secondary_button(self.ctx.t("sheets.export"), self.choose)
        row.addWidget(self.button)

    @property
    def busy(self) -> bool:
        return self.browser is not None or self.job is not None

    def choose(self) -> None:
        suffix = (".pdf", ".docx", ".md")[self.format_box.currentIndex()]
        name, _ = QFileDialog.getSaveFileName(
            self,
            self.ctx.t("sheets.export"),
            "AeroStudy" + suffix,
            f"{self.format_box.currentText()} (*{suffix})",
        )
        if name:
            self.start(Path(name) if name.lower().endswith(suffix) else Path(name + suffix))

    def start(self, path: Path) -> None:
        if self.busy:
            return
        text = self.workspace.editor.toPlainText()
        if not text.strip():
            self.done("sheets.empty_export")
            return
        if path.exists():
            self.done("sheets.exists")
            return
        self.path = path
        self.button.setEnabled(False)
        self.workspace.status.setText(self.ctx.t("sheets.exporting"))
        if path.suffix.lower() != ".pdf":
            self.submit(text)
            return
        if len(text) > 100000:
            self.done("sheets.large")
            return
        if not math_available():
            self.done("sheets.invalid_math")
            return
        view = make_math_view(self)
        view.hide()
        self.browser = cast("QWebEngineView", view)
        self.timer.start(30000)
        cast("MathViewLike", view).show_answer(text, LIGHT)
        self.check_ready()

    def check_ready(self) -> None:
        view = self.browser
        if view is None:
            return
        if not cast("MathViewLike", view).rendered:
            QTimer.singleShot(100, self, self.check_ready)
            return
        js = (
            """(function(){
            if(document.querySelector('.katex-error,.math-error,span.math:not(:has(.katex))'))
                return false;
            try {
                for (const formula of document.querySelectorAll('span.math')) {
                    const tex=formula.querySelector('annotation[encoding="application/x-tex"]');
                    if (!tex) return false;
                    katex.renderToString(tex.textContent,{
                        displayMode:formula.classList.contains('display'),
                        throwOnError:true,trust:false,strict:'ignore',maxSize:20,maxExpand:300
                    });
                }
            } catch (_) {return false;}
            const style=document.createElement('style');
            style.textContent="""
            + json.dumps(PRINT_STYLE)
            + """;
            document.head.appendChild(style);
            document.fonts.ready.then(()=>{window.sheetReady=true;});
            return true;
        })()"""
        )

        def styled(ok: object) -> None:
            if view is not self.browser:
                return
            if ok is not True:
                self.done("sheets.invalid_math")
                return
            self.wait_fonts()

        view.page().runJavaScript(js, 0, styled)

    def wait_fonts(self) -> None:
        view = self.browser
        if view is None:
            return

        def ready(ok: object) -> None:
            if view is not self.browser:
                return
            if ok is True:
                self.print_page()
            else:
                QTimer.singleShot(100, view, self.wait_fonts)

        view.page().runJavaScript("window.sheetReady === true", 0, ready)

    def print_page(self) -> None:
        view = self.browser
        if view is None:
            return

        def receive(data: QByteArray) -> None:
            if view is not self.browser:
                return
            self.timer.stop()
            if data.isEmpty():
                self.done("sheets.export_error")
                return
            self.submit("", bytes(data.data()))

        layout = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(18, 20, 18, 19),
            QPageLayout.Unit.Millimeter,
        )
        view.page().printToPdf(receive, layout)

    def submit(self, text: str, pdf: bytes | None = None) -> None:
        target = self.path

        def run(task: TaskContext) -> None:
            payload = (
                pdf
                if pdf is not None
                else (word_bytes(text) if target.suffix.lower() == ".docx" else text.encode("utf8"))
            )
            task.check_cancelled()
            write_new(target, payload)

        self.job = self.ctx.services.tasks.submit(self.ctx.t("sheets.export"), run)

    def timeout(self) -> None:
        _log.warning("PDF renderer timed out")
        self.done("sheets.export_error")

    def finished(self, event: TaskFinished) -> None:
        if self.job is None or self.job.task_id != event.task_id:
            return
        self.job = None
        if event.state == TaskState.SUCCEEDED:
            self.done("sheets.exported")
        else:
            self.done(event.message_key or "sheets.export_error")

    def done(self, key: str) -> None:
        self.timer.stop()
        if self.browser is not None:
            self.browser.deleteLater()
            self.browser = None
        self.button.setEnabled(True)
        message = (
            self.ctx.t(key, name=self.path.name) if key == "sheets.exported" else self.ctx.t(key)
        )
        if key == "sheets.exported" and self.path.suffix.lower() == ".docx":
            message += " " + self.ctx.t("sheets.word_note")
        self.workspace.status.setText(message)
