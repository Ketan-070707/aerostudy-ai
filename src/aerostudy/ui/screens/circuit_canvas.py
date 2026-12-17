"""Qt schematic symbols with grid snapping and terminal order A to B."""

from typing import override

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen, QPolygon
from PySide6.QtWidgets import QWidget

from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.schematic import HEIGHT, WIDTH, Drawing, Element, Point
from aerostudy.ui.theme import Tokens


class CircuitCanvas(QWidget):
    clicked = Signal(int, int)
    cancel = Signal()
    remove = Signal()
    undo = Signal()
    redo = Signal()

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setMinimumSize(480, 328)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(ctx.t("grid.drawing"))
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.drawing = Drawing()
        self.pending: Point | None = None
        self.cursor_point: Point = (2, 2)
        self.selected: int | None = None
        self.node: Point | None = None
        self.volts: dict[str, str] = {}
        self.nets: dict[Point, str] = {}
        ctx.theme.changed.connect(self.refresh)

    def refresh(self, _tokens: Tokens) -> None:
        self.update()

    def pixel(self, point: Point) -> QPoint:
        x, y = point
        return QPoint(
            32 + round(x * (self.width() - 64) / WIDTH),
            32 + round(y * (self.height() - 64) / HEIGHT),
        )

    def snap(self, pt: QPoint) -> Point:
        x = round((pt.x() - 32) * WIDTH / (self.width() - 64))
        y = round((pt.y() - 32) * HEIGHT / (self.height() - 64))
        return max(0, min(WIDTH, x)), max(0, min(HEIGHT, y))

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.cancel.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self.cursor_point = self.snap(event.position().toPoint())
            self.clicked.emit(*self.cursor_point)

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.cursor_point = self.snap(event.position().toPoint())
        self.update()

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        keys = Qt.Key
        steps: dict[int, Point] = {
            keys.Key_Left: (-1, 0),
            keys.Key_Right: (1, 0),
            keys.Key_Down: (0, 1),
            keys.Key_Up: (0, -1),
        }
        if key in steps:
            x, y = self.cursor_point
            dx, dy = steps[key]
            self.cursor_point = max(0, min(WIDTH, x + dx)), max(0, min(HEIGHT, y + dy))
            self.update()
        elif key in (keys.Key_Space, keys.Key_Return, keys.Key_Enter):
            self.clicked.emit(*self.cursor_point)
        elif key == keys.Key_Escape:
            self.cancel.emit()
        elif key == keys.Key_Delete:
            self.remove.emit()
        elif key == keys.Key_Z and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.undo.emit()
        elif key == keys.Key_Y and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.redo.emit()
        else:
            super().keyPressEvent(event)

    @staticmethod
    def _symbol(p: QPainter, kind: str) -> None:
        if kind == "R":
            p.drawRect(-18, -7, 36, 14)
        elif kind in ("I", "V"):
            p.drawEllipse(QPoint(), 18, 18)
            if kind == "I":
                p.drawLine(-10, 0, 10, 0)
                p.drawLine(10, 0, 3, -5)
                p.drawLine(10, 0, 3, 5)
            else:
                p.drawLine(-13, 0, -5, 0)
                p.drawLine(-9, -4, -9, 4)
                p.drawLine(5, 0, 13, 0)
        elif kind == "L":
            for x in (-18, -9, 0, 9):
                p.drawArc(x, -8, 9, 16, 0, 180 * 16)
        elif kind == "C":
            for sign in (-1, 1):
                p.drawLine(sign * 18, 0, sign * 4, 0)
                p.drawLine(sign * 4, -12, sign * 4, 12)
        else:
            p.drawLine(-18, 0, -10, 0)
            p.drawPolygon(QPolygon([QPoint(-10, -11), QPoint(10, 0), QPoint(-10, 11)]))
            p.drawLine(10, -11, 10, 11)
            p.drawLine(10, 0, 18, 0)
            if kind == "Z":
                p.drawLine(10, -11, 4, -14)
                p.drawLine(10, 11, 16, 14)

    def _branch(self, p: QPainter, e: Element, selected: bool) -> None:
        t = self.ctx.theme.tokens
        a, b = self.pixel(e.a), self.pixel(e.b)
        color = t.success if selected else t.accent if e.kind == "W" else t.text_primary
        p.setPen(QPen(QColor(color), 3 if selected else 2))
        if e.kind == "W":
            p.drawLine(a, b)
            return
        center = (a + b) / 2
        half = (a - b).manhattanLength() // 2
        p.save()
        p.translate(center)
        if a.x() == b.x():
            p.rotate(90 if a.y() < b.y() else -90)
        elif a.x() > b.x():
            p.rotate(180)
        p.drawLine(-half, 0, -18, 0)
        p.drawLine(18, 0, half, 0)
        self._symbol(p, e.kind)
        p.restore()
        text = e.name + "  " + e.value
        width = p.fontMetrics().horizontalAdvance(text)
        if a.y() == b.y():
            x, y = center.x() - width // 2, center.y() - 21
        else:
            x, y = center.x() + 24, center.y() + 5
            if x + width > self.width():
                x = center.x() - width - 24
        self._text(p, x, y, text)

    def _text(self, p: QPainter, x: int, y: int, text: str) -> None:
        metrics = p.fontMetrics()
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, 170)
        x = max(4, min(x, self.width() - metrics.horizontalAdvance(text) - 5))
        p.fillRect(
            x - 2,
            y - metrics.ascent(),
            metrics.horizontalAdvance(text) + 4,
            metrics.height(),
            QColor(self.ctx.theme.tokens.bg_card),
        )
        p.drawText(x, y, text)

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        t = self.ctx.theme.tokens
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(t.border), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for x in range(WIDTH + 1):
                for y in range(HEIGHT + 1):
                    p.drawPoint(self.pixel((x, y)))
            terminals = set(self.drawing.labels)
            for i, e in enumerate(self.drawing.elements):
                self._branch(p, e, i == self.selected)
                terminals.update((e.a, e.b))
            shown: set[str] = set()
            for pt in sorted(terminals, key=lambda n: n not in self.drawing.labels):
                xy = self.pixel(pt)
                x, y = xy.x(), xy.y()
                color = QColor(t.success if pt == self.node else t.accent)
                p.setPen(QPen(color, 2))
                p.setBrush(color)
                p.drawEllipse(xy, 5 if pt == self.node else 3, 5 if pt == self.node else 3)
                name = self.nets.get(pt, self.drawing.labels.get(pt, ""))
                if not name:
                    continue
                if self.drawing.labels.get(pt) == "0":
                    p.drawLine(x, y, x, y + 12)
                    for j in range(3):
                        w = 10 - 3 * j
                        p.drawLine(x - w, y + 12 + 5 * j, x + w, y + 12 + 5 * j)
                if name in shown and pt not in self.drawing.labels:
                    continue
                shown.add(name)
                label = name + ("   " + self.volts[name] if name in self.volts else "")
                p.setPen(QColor(t.success if self.volts else t.text_secondary))
                self._text(p, x + 7, y - 9, label)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(t.warning), 2, Qt.PenStyle.DashLine))
            here = self.pixel(self.cursor_point)
            if self.pending is not None:
                start = self.pixel(self.pending)
                p.drawEllipse(start, 6, 6)
                p.drawLine(start, here)
            if self.hasFocus():
                p.drawEllipse(here, 8, 8)
