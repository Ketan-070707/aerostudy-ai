"""Flight lab presets and exportable, interactive flight curves."""

import logging
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox

from aerostudy.aeronautics.curves import Curve
from aerostudy.ui.components import Card, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.science import SciencePlot
from aerostudy.ui.screens.flight_forms import EXAMPLE

_log = logging.getLogger(__name__)

# Real aircraft contain only maximum takeoff mass and wing area (non-amphibious).
# Each URL is shown with its access date before loading the corresponding values.
PRESETS = {
    "Campus 1200": (EXAMPLE, ""),
    "Campus 750": (
        {
            **EXAMPLE,
            "mass": "750",
            "area": "12",
            "speed": "50",
            "chord": "1.2",
            "clMax": "1.4",
            "cd0": "0.03",
            "k": "0.05",
            "available": "45",
        },
        "",
    ),
    "Cessna Caravan": (
        {"mass": "3629", "area": "25.96"},
        "https://cessna.txtav.com/en/turboprop/caravan",
    ),
    "Cessna Grand Caravan EX-Pod": (
        {"mass": "3995", "area": "25.96"},
        "https://cessna.txtav.com/en/turboprop/grand-caravan-ex",
    ),
}


class FlightChart(Card):
    def __init__(self, ctx: UiContext, name: str) -> None:
        super().__init__()
        self.ctx = ctx
        self.name = name
        self.body.setContentsMargins(10, 10, 10, 10)
        row = QHBoxLayout()
        title = QLabel(ctx.t("aero.chart." + name))
        title.setObjectName("CardTitle")
        row.addWidget(title, 1)
        self.reset = secondary_button(ctx.t("aero.fit"), self.fit)
        self.png = secondary_button("PNG", lambda: self.save("png"))
        self.csv = secondary_button("CSV", lambda: self.save("csv"))
        for button in (self.reset, self.png, self.csv):
            button.setAccessibleName(title.text() + " " + button.text())
            button.setStyleSheet("padding: 4px 7px;")
            row.addWidget(button)
        self.body.addLayout(row)
        x = "CL" if name == "polar" else "V (m/s)"
        y = {"power": "P (kW)", "thrust": "T (N)", "polar": "CD"}[name]
        self.graph = SciencePlot(ctx.theme, x, y)
        self.graph.setMinimumHeight(155)
        self.body.addWidget(self.graph)
        self.marker = self.graph.plot.plot([], [], pen=None, symbol="o", symbolSize=10)

    def display(self, curve: Curve) -> None:
        self.marker.setData(
            [curve.selected],
            [curve.y[curve.x.index(curve.selected)]],
            symbolBrush=self.ctx.theme.tokens.success,
        )
        self.graph.set_series(curve.x, curve.y)
        self.show()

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
            _log.exception("Flight graph export failed")
            QMessageBox.warning(self, title, self.ctx.t("science.export"))
