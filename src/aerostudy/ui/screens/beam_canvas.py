"""Scaled beam drawing. A gesture commits only at release, through the numeric form."""

from math import hypot
from typing import override

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen, QPolygon
from PySide6.QtWidgets import QWidget

from aerostudy.mechanics.statics import StaticsError
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.statics_forms import scalar_si

type Entry = tuple[str, str, str, str]
SUPPORTS = ("pin", "roller", "fixed")
BASE = 68
EDGE = 50


def _read(text: str, unit: str = "m") -> float | None:
    try:
        return float(scalar_si(text, unit))
    except StaticsError:
        # Incomplete fields are normal while typing. The solver reports invalid data.
        return None


class BeamCanvas(QWidget):
    placed = Signal(str, float)
    moved = Signal(int, float)
    removed = Signal(int)
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.length = 0.0
        self.entries: list[Entry] = []
        self.tool = ""
        self.selected = -1
        self.drag: float | None = None
        self.setMinimumWidth(420)
        self.setFixedHeight(132)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(ctx.t("beam.drawing"))
        self.setToolTip(ctx.t("beam.gestures"))
        ctx.theme.changed.connect(lambda: self.update())

    def sync(self, length: str, entries: list[Entry]) -> None:
        self.length = _read(length) or 0
        self.entries = entries
        if self.selected >= len(entries):
            self.selected = -1
        self.drag = None
        self.update()

    def pixel(self, x: float) -> int:
        return EDGE + round((self.width() - 2 * EDGE) * x / self.length)

    def position(self, px: int) -> float:
        ratio = (px - EDGE) / (self.width() - 2 * EDGE)
        return min(100, max(0, round(ratio * 100))) * self.length / 100

    def handle(self, index: int) -> QPoint:
        kind, pos, _, _ = self.entries[index]
        x = self.drag if self.drag is not None and index == self.selected else _read(pos)
        if x is None or not 0 <= x <= self.length or self.length <= 0:
            return QPoint(-100, -100)
        return QPoint(self.pixel(x), BASE + (14 if kind in SUPPORTS else -21))

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self.length <= 0:
            return
        self.setFocus()
        pt = event.position().toPoint()
        if self.tool:
            self.placed.emit(self.tool, self.position(pt.x()))
            return
        self.selected = -1
        nearest = 32
        for i in range(len(self.entries)):
            diff = self.handle(i) - pt
            distance = hypot(diff.x(), diff.y())
            if distance < nearest:
                self.selected = i
                nearest = distance
        self.update()

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.selected >= 0 and self.length > 0 and event.buttons() & Qt.MouseButton.LeftButton:
            self.drag = self.position(round(event.position().x()))
            self.update()

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.drag is not None:
            self.drag = None
            self.moved.emit(self.selected, self.position(round(event.position().x())))
            self.update()

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_Z:
                self.undo_requested.emit()
                return
            if key == Qt.Key.Key_Y:
                self.redo_requested.emit()
                return
        if key == Qt.Key.Key_Escape:
            self.drag = None
            self.selected = -1
            self.update()
            return
        if self.selected >= 0:
            if key == Qt.Key.Key_Delete:
                self.removed.emit(self.selected)
                return
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right) and self.length > 0:
                x = _read(self.entries[self.selected][1])
                if x is not None:
                    step = self.length / 100 * (1 if key == Qt.Key.Key_Right else -1)
                    self.moved.emit(self.selected, max(0, min(self.length, x + step)))
                return
        super().keyPressEvent(event)

    def _label(self, p: QPainter, x: int, y: int, text: str) -> None:
        width = p.fontMetrics().horizontalAdvance(text)
        p.drawText(max(0, min(x - width // 2, self.width() - width)), y, text)

    @staticmethod
    def _arrow(p: QPainter, x: int, y: int, dx: float, dy: float) -> None:
        size = hypot(dx, dy)
        if not size:
            p.drawEllipse(QPoint(x, y), 3, 3)
            return
        u, v = dx / size, dy / size
        end = QPointF(x + dx / 2, y + dy / 2)
        p.drawLine(QPointF(x - dx / 2, y - dy / 2), end)
        for side in (-1, 1):
            p.drawLine(end, end - QPointF(7 * u + side * 4 * v, 7 * v - side * 4 * u))

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        colors = self.ctx.theme.tokens
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QColor(colors.text_secondary))
            if self.length <= 0:
                p.drawText(
                    self.rect(), Qt.AlignmentFlag.AlignCenter, self.ctx.t("beam.enterLength")
                )
                return
            p.setPen(QPen(QColor(colors.accent), 5))
            p.drawLine(EDGE, BASE, self.width() - EDGE, BASE)
            ticks = {0.0, self.length}
            for i, (kind, _, a, b) in enumerate(self.entries):
                pt = self.handle(i)
                x = pt.x()
                if x < 0:
                    continue
                pos = (
                    self.drag
                    if self.drag is not None and i == self.selected
                    else _read(self.entries[i][1])
                )
                if pos is not None:
                    ticks.add(pos)
                if i == self.selected:
                    p.setPen(QPen(QColor(colors.success), 1, Qt.PenStyle.DashLine))
                    p.drawEllipse(pt, 21, 21)
                p.setPen(
                    QPen(QColor(colors.text_primary if kind in SUPPORTS else colors.warning), 2)
                )
                if kind == "fixed":
                    p.drawLine(x, BASE - 18, x, BASE + 20)
                    for y in range(BASE - 18, BASE + 21, 7):
                        p.drawLine(x, y, x - 7, y + 6)
                elif kind in SUPPORTS:
                    p.drawPolygon(
                        QPolygon(
                            [
                                QPoint(x, BASE + 3),
                                QPoint(x - 12, BASE + 19),
                                QPoint(x + 12, BASE + 19),
                            ]
                        )
                    )
                    if kind == "roller":
                        for j in (-7, 7):
                            p.drawEllipse(QPoint(x + j, BASE + 23), 3, 3)
                elif kind == "couple":
                    couple = _read(a, "N·m")
                    if not couple:
                        p.drawEllipse(pt, 4, 4)
                        self._label(p, x, 17, "?" if couple is None else "0 N·m")
                        continue
                    sign = 1 if couple > 0 else -1
                    p.drawArc(x - 15, BASE - 37, 30, 30, 0, sign * 270 * 16)
                    tip = BASE - 22 + sign * 15
                    p.drawLine(x, tip, x - 6, tip - 4)
                    p.drawLine(x, tip, x - 6, tip + 4)
                    self._label(p, x, 17, self._quantity(a, "N·m"))
                elif kind == "force":
                    fx, fy = _read(a, "N"), _read(b, "N")
                    if fx is None or fy is None:
                        p.drawEllipse(pt, 4, 4)
                        self._label(p, x, 17, "?")
                        continue
                    scale = 34 / (hypot(fx, fy) or 1)
                    self._arrow(p, x, BASE - 22, fx * scale, -fy * scale)
                    text = (
                        self._quantity(b, "N")
                        if not fx
                        else f"({self._quantity(a, 'N')} ; {self._quantity(b, 'N')})"
                    )
                    self._label(p, x, 17, text)
                else:
                    stop = _read(a)
                    q = _read(b.strip().removesuffix("/m"), "N")
                    if q and stop is not None and pos is not None and pos < stop <= self.length:
                        right = self.pixel(stop)
                        ticks.add(stop)
                        p.drawLine(x, BASE - 37, right, BASE - 37)
                        count = max(1, (right - x) // 40)
                        for j in range(count + 1):
                            self._arrow(
                                p,
                                x + round((right - x) * j / count),
                                BASE - 21,
                                0,
                                28 if q < 0 else -28,
                            )
                        self._label(p, (x + right) // 2, 17, self._quantity(b, "N/m"))
                    else:
                        p.drawEllipse(pt, 4, 4)
            p.setPen(QPen(QColor(colors.text_secondary), 1))
            p.drawLine(EDGE, BASE + 32, self.width() - EDGE, BASE + 32)
            occupied = -1
            for value in sorted(ticks):
                px = self.pixel(value)
                p.drawLine(px, BASE + 28, px, BASE + 36)
                text = f"{value:.6g} m"
                if self.ctx.services.translator.language == "fr":
                    text = text.replace(".", ",")
                half = p.fontMetrics().horizontalAdvance(text) // 2
                if value in (0, self.length) or (
                    px - half > occupied and px + half < self.width() - EDGE - 42
                ):
                    self._label(p, px, BASE + 54, text)
                    occupied = px + half + 6

    @staticmethod
    def _quantity(text: str, unit: str) -> str:
        s = text.strip()
        if not s:
            return "?"
        return f"{s} {unit}" if s[-1].isdigit() else s
