"""Shared science plot card with view controls and exports."""

import logging
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox

from aerostudy.ui.components import Card, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.science import SciencePlot

_log = logging.getLogger(__name__)


class PlotCard(Card):
    def __init__(self, ctx: UiContext, name: str, heading: str, x: str, y: str) -> None:
        super().__init__()
        self.ctx = ctx
        self.name = name
        self.body.setContentsMargins(10, 10, 10, 10)
        row = QHBoxLayout()
        title = QLabel(heading)
        title.setObjectName("CardTitle")
        row.addWidget(title, 1)
        self.reset = secondary_button(ctx.t("science.fit"), self.fit)
        self.png = secondary_button("PNG", lambda: self.save("png"))
        self.csv = secondary_button("CSV", lambda: self.save("csv"))
        for button in (self.reset, self.png, self.csv):
            button.setAccessibleName(title.text() + " " + button.text())
            button.setStyleSheet("padding: 4px 7px;")
            row.addWidget(button)
        self.body.addLayout(row)
        self.graph = SciencePlot(ctx.theme, x, y)
        self.graph.setMinimumHeight(155)
        self.body.addWidget(self.graph)

    def fit(self) -> None:
        self.graph.plot.autoRange()

    def save(self, suffix: str) -> None:
        if self.isHidden():
            return
        title = self.ctx.t("science." + suffix)
        filename, _ = QFileDialog.getSaveFileName(
            self, title, f"{self.name}.{suffix}", f"*.{suffix}"
        )
        if not filename:
            return
        try:
            export = self.graph.export_csv if suffix == "csv" else self.graph.export_png
            export(Path(filename))
        except OSError:
            _log.exception("Graph export failed")
            QMessageBox.warning(self, title, self.ctx.t("science.export"))
