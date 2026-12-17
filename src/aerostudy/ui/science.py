"""Reusable lab inputs and plots. No imports from the future solvers."""

import csv
import math
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, cast

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from aerostudy.ui.components import text_field
from aerostudy.ui.math_view import MathViewLike, make_math_view, math_available
from aerostudy.ui.theme import ThemeManager, Tokens


class ExpressionInput(QWidget):
    """Preview LaTeX with the locked local renderer. Never execute the input."""

    def __init__(self, theme: ThemeManager, t: Callable[[str], str]) -> None:
        super().__init__()
        self.theme = theme
        self.translate = t
        self.field = text_field(t("science.placeholder"))
        self.field.setMaxLength(1000)
        self.field.setAccessibleName(t("science.expression"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.body = layout
        layout.addWidget(self.field)
        self.fallback = QLabel()
        self.fallback.setTextFormat(Qt.TextFormat.PlainText)
        self.fallback.setWordWrap(True)
        self.view: MathViewLike | None = None
        self.browser: QWidget | None = None
        layout.addWidget(self.fallback)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(240)
        self.timer.timeout.connect(self.refresh)
        self.field.textChanged.connect(lambda: self.timer.start())
        theme.changed.connect(self.refresh)

    def preview_text(self) -> str:
        if self.view and self.browser and not self.browser.isHidden():
            return self.view.toPlainText()
        return self.fallback.text()

    def refresh(self) -> None:
        self.show_latex(self.field.text().strip())

    def show_latex(self, text: str) -> None:
        render = bool(text) and math_available()
        if render and self.browser is None:
            self.browser = make_math_view(self)
            self.view = cast("MathViewLike", self.browser)
            self.body.addWidget(self.browser)
        if self.browser is not None:
            self.browser.setVisible(render)
        self.fallback.setVisible(not render)
        self.fallback.setText("" if render else text)
        if render and self.view:
            self.view.show_answer("$$" + text + "$$", self.theme.tokens)


class SciencePlot(QWidget):
    """One finite series in displayed units, with mouse zoom, pan and data export."""

    def __init__(self, theme: ThemeManager, x_label: str, y_label: str) -> None:
        super().__init__()
        import pyqtgraph as pg  # pyright: ignore[reportMissingTypeStubs]

        self.labels = (x_label, y_label)
        self.breaks: set[int] = set()
        self.rows: list[tuple[float, float]] = []
        self.plot: Any = pg.PlotWidget(parent=self, enableMenu=False)
        self.plot.hideButtons()
        self.plot.showGrid(x=True, y=True, alpha=0.18)
        self.curve: Any = self.plot.plot([], [], antialias=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.plot)
        theme.changed.connect(self._style)
        self._style(theme.tokens)

    def _style(self, tokens: Tokens) -> None:
        self.plot.setBackground(tokens.bg_card)
        for side, label in zip(("bottom", "left"), self.labels, strict=True):
            axis = self.plot.getAxis(side)
            # PyQtGraph recomputes the multiplier even when disabling prefixes on theme changes.
            axis.setSIPrefixEnableRanges(())
            axis.enableAutoSIPrefix(False)
            axis.setPen(tokens.border)
            axis.setTextPen(tokens.text_secondary)
            axis.setLabel(text=label, color=tokens.text_primary)
        self.curve.setPen(color=tokens.accent, width=3)

    def set_series(
        self, x: Sequence[float], y: Sequence[float], breaks: Sequence[int] = ()
    ) -> None:
        if len(x) != len(y) or len(x) < 2 or not all(math.isfinite(v) for a in (x, y) for v in a):
            raise ValueError("Expected at least two finite pairs")
        self.rows = list(zip(x, y, strict=True))
        self.breaks = set(breaks)
        xs, ys = list(x), list(y)
        for index in sorted(self.breaks, reverse=True):
            xs.insert(index, x[index])
            ys.insert(index, math.nan)
        self.curve.setData(xs, ys, connect="finite")
        self.plot.autoRange()

    def export_csv(self, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(self.labels)
            for index, row in enumerate(self.rows):
                if index in self.breaks:
                    writer.writerow([])
                writer.writerow(row)

    def export_png(self, path: Path) -> None:
        if not self.grab().save(str(path), "PNG"):
            raise OSError("Cannot save plot")
