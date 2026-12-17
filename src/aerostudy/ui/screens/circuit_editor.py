"""Editable grid with DC feedback and explicit transfer to the netlist tabs."""

import logging
from collections import deque

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.electronics.dc import Branch, CircuitError, OperatingPoint
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.circuit_canvas import CircuitCanvas
from aerostudy.ui.screens.circuit_input import calculate
from aerostudy.ui.screens.schematic import DIVIDER, KINDS, Drawing, Point

_log = logging.getLogger(__name__)
type Solution = tuple[list[Branch], OperatingPoint]


def loop(first: Branch, parts: list[Branch]) -> list[tuple[Branch, int]]:
    """One closed path through the selected branch, in traversal order."""
    queue: deque[tuple[str, list[tuple[Branch, int]]]] = deque([(first.b, [(first, 1)])])
    visited = {first.b}
    while queue:
        node, path = queue.popleft()
        if node == first.a:
            return path
        for p in parts:
            if p == first or node not in (p.a, p.b):
                continue
            other, sign = (p.b, 1) if p.a == node else (p.a, -1)
            if other not in visited:
                visited.add(other)
                queue.append((other, [*path, (p, sign)]))
    return []


class CircuitEditor(QWidget):
    transfer = Signal(int, str)

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.drawing = Drawing()
        self.past: list[Drawing] = []
        self.future: list[Drawing] = []
        self.task: TaskHandle[Solution] | None = None
        self.solution: Solution | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(180)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        top = QHBoxLayout()
        layout.addLayout(top)
        schematic = Card()
        top.addWidget(schematic, 3)
        toolbar = QHBoxLayout()
        self.tool = QComboBox()
        self.tool.setAccessibleName(ctx.t("grid.tool"))
        for key in ("select", *KINDS, "ground", "label"):
            self.tool.addItem(ctx.t("grid." + key), key)
        toolbar.addWidget(self.tool, 1)
        self.undo = secondary_button(ctx.t("grid.undo"), self.undo_edit)
        self.redo = secondary_button(ctx.t("grid.redo"), self.redo_edit)
        self.clear = secondary_button(ctx.t("dc.clear"), lambda: self.commit(Drawing()))
        for button in (self.undo, self.redo, self.clear):
            button.setStyleSheet("padding: 4px 8px;")
            toolbar.addWidget(button)
        schematic.body.addLayout(toolbar)
        self.canvas = CircuitCanvas(ctx)
        self.canvas.clicked.connect(self.click)
        self.canvas.cancel.connect(self.cancel)
        self.canvas.remove.connect(self.remove)
        self.canvas.undo.connect(self.undo_edit)
        self.canvas.redo.connect(self.redo_edit)
        schematic.body.addWidget(self.canvas, 1)
        self.hint = plain_label()
        self.hint.setObjectName("Secondary")
        self.hint.setWordWrap(True)
        schematic.body.addWidget(self.hint)
        side = Card(ctx.t("grid.inspector"))
        top.addWidget(side, 2)
        self.selection = plain_label()
        self.selection.setWordWrap(True)
        side.body.addWidget(self.selection)
        self.value = text_field(ctx.t("grid.value"))
        self.value.setMaxLength(64)
        self.value.setAccessibleName(ctx.t("grid.value"))
        self.value.returnPressed.connect(self.apply_value)
        side.body.addWidget(self.value)
        actions = QGridLayout()
        self.apply = primary_button(ctx.t("grid.apply"), self.apply_value)
        self.delete = secondary_button(ctx.t("grid.delete"), self.remove)
        actions.addWidget(self.apply, 0, 0)
        actions.addWidget(self.delete, 0, 1)
        side.body.addLayout(actions)
        self.example = secondary_button(ctx.t("dc.example"), lambda: self.commit(DIVIDER))
        side.body.addWidget(self.example)
        self.to_dc = secondary_button(ctx.t("grid.dc"), lambda: self.send(0))
        self.to_ac = secondary_button(ctx.t("grid.ac"), lambda: self.send(1))
        side.body.addWidget(self.to_dc)
        side.body.addWidget(self.to_ac)
        self.status = plain_label()
        self.status.setWordWrap(True)
        side.body.addWidget(self.status)
        self.results = plain_label()
        self.results.setObjectName("EmptyTitle")
        self.results.setWordWrap(True)
        side.body.addWidget(self.results)
        side.body.addStretch()
        feedback = Card(ctx.t("grid.laws"))
        self.laws = plain_label()
        self.laws.setWordWrap(True)
        feedback.body.addWidget(self.laws)
        limits = plain_label(ctx.t("grid.limits"))
        limits.setWordWrap(True)
        limits.setObjectName("Secondary")
        feedback.body.addWidget(limits)
        layout.addWidget(feedback)
        self.tool.currentIndexChanged.connect(self.choose)
        self.refresh()

    def cancel(self) -> None:
        self.tool.setCurrentIndex(0)
        self.choose()

    def choose(self) -> None:
        self.canvas.pending = None
        self.canvas.selected = None
        self.canvas.node = None
        self.canvas.update()
        mode = self.tool.currentData()
        self.hint.setText(
            self.ctx.t(
                "grid.pick"
                if mode == "select"
                else "grid.single"
                if mode in ("ground", "label")
                else "grid.first"
            )
        )
        self.selection.setText(self.ctx.t("grid.value"))
        self.apply.setEnabled(False)
        self.delete.setEnabled(False)
        self.value.setEnabled(mode not in ("ground", "W"))
        self.explain()

    def warning(self, exc: CircuitError) -> None:
        _log.info("Circuit drawing rejected: %s", exc.detail)
        self.hint.setText(self.ctx.t(exc.message_key))

    def click(self, x: int, y: int) -> None:
        point = x, y
        mode = str(self.tool.currentData())
        try:
            if mode == "ground":
                self.commit(self.drawing.named(point, "0"))
            elif mode == "label":
                self.drawing.named(point, "tmp")
                self.select(None, point)
            elif mode == "select":
                hits = [i for i, e in enumerate(self.drawing.elements) if point in e.points()]
                if (
                    point in self.drawing.labels
                    and self.canvas.node != point
                    and self.canvas.selected not in hits
                ):
                    self.select(None, point)
                elif hits:
                    old = self.canvas.selected
                    if (
                        old is not None
                        and old in hits
                        and hits.index(old) == len(hits) - 1
                        and point in self.drawing.labels
                    ):
                        self.select(None, point)
                    else:
                        index = (
                            (hits.index(old) + 1) % len(hits)
                            if old is not None and old in hits
                            else 0
                        )
                        self.select(hits[index], None)
                else:
                    self.cancel()
            elif self.canvas.pending is None:
                self.canvas.pending = point
                self.hint.setText(self.ctx.t("grid.second"))
                self.canvas.update()
            else:
                value = self.value.text().strip()
                item = self.drawing.added(mode, self.canvas.pending, point, value)
                self.commit(item)
                self.select(len(item.elements) - 1, None)
                if mode != "W" and not value:
                    self.value.setFocus()
        except CircuitError as exc:
            self.warning(exc)

    def select(self, index: int | None, point: Point | None) -> None:
        self.cancel()
        self.canvas.selected = index
        self.canvas.node = point
        if index is not None:
            e = self.drawing.elements[index]
            self.selection.setText(self.ctx.t("grid." + e.kind) + "   ·   " + e.name)
            self.value.setText(e.value)
            self.value.setEnabled(e.kind != "W")
        elif point is not None:
            self.selection.setText(self.ctx.t("grid.label"))
            self.value.setText(self.drawing.labels.get(point, ""))
            self.value.setFocus()
        self.apply.setEnabled(self.value.isEnabled())
        self.delete.setEnabled(True)
        self.canvas.update()
        self.explain()

    def apply_value(self) -> None:
        if not self.apply.isEnabled():
            return
        i = self.canvas.selected
        point = self.canvas.node
        text = self.value.text().strip()
        try:
            if point is not None:
                new = self.drawing.named(point, text)
            elif i is not None:
                new = self.drawing.changed(i, text)
            else:
                return
            self.commit(new)
            self.select(i, point)
        except CircuitError as exc:
            self.warning(exc)

    def remove(self) -> None:
        if self.canvas.node is not None:
            self.commit(self.drawing.named(self.canvas.node, ""))
        elif self.canvas.selected is not None:
            self.commit(self.drawing.changed(self.canvas.selected, None))

    def commit(self, drawing: Drawing) -> None:
        if drawing != self.drawing:
            self.past = [*self.past[-99:], self.drawing]
            self.future.clear()
            self.drawing = drawing
        self.refresh()

    def undo_edit(self) -> None:
        if self.past:
            self.future.append(self.drawing)
            self.drawing = self.past.pop()
            self.refresh()

    def redo_edit(self) -> None:
        if self.future:
            self.past.append(self.drawing)
            self.drawing = self.future.pop()
            self.refresh()

    def refresh(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        self.undo.setEnabled(bool(self.past))
        self.redo.setEnabled(bool(self.future))
        self.solution = None
        self.canvas.volts = {}
        self.canvas.drawing = self.drawing
        self.canvas.nets = {}
        self.cancel()
        self.value.clear()
        self.results.clear()
        self.to_dc.setEnabled(False)
        self.to_ac.setEnabled(False)
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("grid.start"))
        try:
            self.canvas.nets = self.drawing.nets()
        except CircuitError as exc:
            self.warning(exc)
            self.status.setText(self.ctx.t(exc.message_key))
            return
        if self.drawing.netlist():
            self.to_dc.setEnabled(True)
            self.to_ac.setEnabled(not any(e.kind in ("D", "Z") for e in self.drawing.elements))
            self.status.setText(self.ctx.t("dc.busy"))
            self.timer.start()

    def send(self, index: int) -> None:
        self.transfer.emit(index, self.drawing.netlist())

    def compute(self) -> None:
        text = self.drawing.netlist()

        def run(task: TaskContext) -> Solution:
            task.check_cancelled()
            parts, dc = calculate(text, "", check=task.check_cancelled)
            assert isinstance(dc, OperatingPoint)
            return parts, dc

        self.task = self.ctx.services.tasks.submit(self.ctx.t("grid.title"), run)

    def fmt(self, x: float, unit: str) -> str:
        if unit == "A" and 0 < abs(x) < 1:
            unit = "mA"
            x *= 1000
        text = f"{x:.6g}"
        if self.ctx.services.translator.language == "fr":
            text = text.replace(".", ",")
        return text + " " + unit

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(
                self.ctx.t(event.message_key or "error.generic", **dict(event.params))
            )
            return
        self.solution = job.result()
        _, dc = self.solution
        self.canvas.volts = {n: self.fmt(v, "V") for n, v in dc.volts.items()}
        self.canvas.update()
        self.status.setText(self.ctx.t("dc.done"))
        set_tone(self.status, "success")
        self.results.setText("   ·   ".join(f"{n} = {v}" for n, v in self.canvas.volts.items()))
        self.explain()

    def explain(self) -> None:
        self.laws.clear()
        if not self.solution:
            return
        parts, dc = self.solution
        index = self.canvas.selected
        chosen = self.drawing.elements[index].name if index is not None else ""
        first = next(
            (p for p in parts if p.name == chosen),
            next((p for p in parts if p.kind == "R"), parts[0]),
        )
        node = (
            self.canvas.nets.get(self.canvas.node, first.b)
            if self.canvas.node is not None
            else first.b
        )
        lines = [
            f"{first.name}   {first.a} → {first.b}    U = {self.fmt(dc.drops[first.name], 'V')}"
            f"I = {self.fmt(dc.amps[first.name], 'A')}"
        ]
        if first.kind == "R":
            lines[0] += (
                f"    ·    U = {self.fmt(first.value, 'Ω')} · {self.fmt(dc.amps[first.name], 'A')}"
            )
        terms = [
            self.fmt(sign * dc.amps[p.name], "A")
            for p in parts
            for n, sign in ((p.a, 1), (p.b, -1))
            if n == node
        ]
        if terms:
            lines.append(
                self.ctx.t("grid.node", name=node)
                + "   "
                + " + ".join(f"({v})" for v in terms)
                + " = 0 A"
            )
        path = loop(first, parts)
        if path:
            terms = [f"{p.name} ({self.fmt(sign * dc.drops[p.name], 'V')})" for p, sign in path]
            lines.append(self.ctx.t("grid.loop") + "   " + " + ".join(terms) + " = 0 V")
        self.laws.setText("\n".join(lines))
