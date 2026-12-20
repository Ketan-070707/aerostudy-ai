"""Interactive example for the science components, independent of user data."""

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from aerostudy.core.i18n import Translator
from aerostudy.mathematics.units import UnitError, parse_si
from aerostudy.ui.components import Card, primary_button, secondary_button, text_field
from aerostudy.ui.science import ExpressionInput, SciencePlot
from aerostudy.ui.theme import ThemeManager

_log = logging.getLogger(__name__)


class ScienceGallery(QWidget):
    """Constant speed in SI for one minute. Formula edits are previews only."""

    def __init__(self, theme: ThemeManager, translator: Translator) -> None:
        super().__init__()
        self.t = t = translator.t
        self.setWindowTitle(t("science.title"))
        self.setObjectName("ContentArea")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(14)
        title = QLabel(t("science.title"))
        title.setObjectName("ScreenTitle")
        layout.addWidget(title)
        caption = QLabel(t("science.example"))
        caption.setObjectName("Secondary")
        layout.addWidget(caption)
        inputs = QHBoxLayout()
        inputs.setSpacing(16)
        layout.addLayout(inputs)
        speed = Card(t("science.velocity"))
        inputs.addWidget(speed, 2)
        self.field = text_field("65 km/h", "65 km/h")
        self.field.setAccessibleName(t("science.velocity"))
        self.field.setMaxLength(128)
        speed.body.addWidget(self.field)
        hint = QLabel(t("science.units"))
        hint.setObjectName("Secondary")
        speed.body.addWidget(hint)
        self.result = QLabel()
        self.result.setWordWrap(True)
        speed.body.addWidget(self.result)
        formula = Card(t("science.expression"))
        inputs.addWidget(formula, 3)
        self.editor = ExpressionInput(theme, t)
        self.editor.field.setText(r"d(t)=v\cdot t")
        formula.body.addWidget(self.editor)
        note = QLabel(t("science.note"))
        note.setWordWrap(True)
        note.setObjectName("Secondary")
        formula.body.addWidget(note)
        chart = Card(t("science.plot"))
        layout.addWidget(chart, 1)
        self.plot = SciencePlot(theme, t("science.time"), t("science.distance"))
        chart.body.setAlignment(Qt.AlignmentFlag(0))
        chart.body.addWidget(self.plot, 1)
        actions = QHBoxLayout()
        actions.addWidget(QLabel(t("science.zoom")))
        actions.addStretch()
        self.reset = secondary_button(t("science.reset"), lambda: self.plot.plot.autoRange())
        self.csv = secondary_button(t("science.csv"), lambda: self.save("csv"))
        self.png = primary_button(t("science.png"), lambda: self.save("png"))
        for button in (self.reset, self.csv, self.png):
            actions.addWidget(button)
        chart.body.addLayout(actions)
        self.field.textChanged.connect(self.calculate)
        self.calculate()

    def calculate(self) -> None:
        try:
            speed = parse_si(self.field.text(), "m/s")
        except UnitError as error:
            _log.debug("Invalid speed: %s", error.detail)
            message = self.t(error.message_key)
        else:
            if 0 <= speed <= 10000:
                times = list(range(61))
                self.plot.set_series(times, [speed * t for t in times])
                self.result.setText(f"{speed:.6g} m/s")
                message = ""
            else:
                message = self.t("science.range")
        if message:
            self.result.setText(message)
        for widget in (self.reset, self.csv, self.png):
            widget.setEnabled(not message)
        self.plot.setVisible(not message)

    def save(self, suffix: str) -> None:
        title = self.t("science." + suffix)
        filename, _ = QFileDialog.getSaveFileName(self, title, "distance." + suffix, f"*.{suffix}")
        if not filename:
            return
        try:
            export = self.plot.export_png if suffix == "png" else self.plot.export_csv
            export(Path(filename))
        except OSError:
            _log.exception("Plot export failed")
            QMessageBox.warning(self, title, self.t("science.export"))
