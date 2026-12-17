"""Planar beam input and interactive result diagrams."""

from collections.abc import Callable
from typing import Literal

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mechanics.beam import Beam, BeamError, Load, Support, Uniform, solve
from aerostudy.mechanics.statics import StaticsError
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.beam_canvas import BeamCanvas, Entry
from aerostudy.ui.screens.plot_card import PlotCard
from aerostudy.ui.screens.statics_forms import scalar_si
from aerostudy.ui.theme import Tokens

type Snapshot = tuple[str, list[Entry]]
KINDS = ("pin", "roller", "fixed", "force", "couple", "uniform")
FIELDS = {"force": ("fx", "fy"), "couple": ("c",), "uniform": ("end", "q")}
PLOTS: tuple[Literal["t", "m", "n"], ...] = ("t", "m", "n")


def parse_beam(length: str, entries: list[Entry]) -> Beam:
    def value(text: str, unit: str = "m") -> float:
        if unit == "N/m":
            text = text.strip()
            if text.endswith("N/m"):
                text = text[:-2]
            elif text.endswith("N"):
                raise BeamError("Expected a line load")
            unit = "N"
        try:
            return float(scalar_si(text, unit))
        except StaticsError as exc:
            raise BeamError("Invalid scalar") from exc

    supports: list[Support] = []
    loads: list[Load] = []
    lines: list[Uniform] = []
    for kind, position, a, b in entries:
        x = value(position)
        if kind == "force":
            loads.append(Load(x, value(a, "N"), value(b, "N")))
        elif kind == "couple":
            loads.append(Load(x, couple=value(a, "N·m")))
        elif kind == "uniform":
            lines.append(Uniform(x, value(a), value(b, "N/m")))
        elif kind == "pin" or kind == "roller" or kind == "fixed":
            supports.append(Support(x, kind))
        else:
            raise BeamError("Unknown entry")
    return solve(value(length), supports, loads, lines)


class BeamRow(QWidget):
    def __init__(self, ctx: UiContext, entry: Entry, changed: Callable[[], None]) -> None:
        super().__init__()
        self.ctx = ctx
        self.changed = changed
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.kind = QComboBox()
        self.kind.setAccessibleName(ctx.t("beam.type"))
        for k in KINDS:
            self.kind.addItem(ctx.t("beam." + k), k)
        self.kind.setCurrentIndex(KINDS.index(entry[0]))
        self.kind.setFixedWidth(self.kind.sizeHint().width() + 16)
        row.addWidget(self.kind)
        self.position = text_field("", entry[1])
        self.position.setFixedWidth(126)
        self.a = text_field("", entry[2])
        self.b = text_field("", entry[3])
        self.labels = [plain_label() for _ in range(3)]
        for label, field in zip(self.labels, (self.position, self.a, self.b), strict=True):
            row.addWidget(label)
            row.addWidget(field, 1)
            field.textChanged.connect(changed)
        row.addStretch(1)
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.update_fields()

    def update_fields(self) -> None:
        keys = ("x", *FIELDS.get(str(self.kind.currentData()), ()))
        for i, field in enumerate((self.position, self.a, self.b)):
            field.setVisible(i < len(keys))
            self.labels[i].setVisible(i < len(keys))
            if i < len(keys):
                title = self.ctx.t("beam." + keys[i])
                self.labels[i].setText(title)
                field.setAccessibleName(title)
        self.changed()

    def entry(self) -> Entry:
        return str(self.kind.currentData()), self.position.text(), self.a.text(), self.b.text()


class BeamPlot(PlotCard):
    def __init__(self, ctx: UiContext, name: str, heading: str, x: str, y: str) -> None:
        super().__init__(ctx, name, heading, x, y)
        self.caption = plain_label()
        self.caption.setWordWrap(True)
        self.body.addWidget(self.caption)
        if name == "beam-m":
            ctx.theme.changed.connect(self.style_moment)
            self.style_moment(ctx.theme.tokens)

    def style_moment(self, tokens: Tokens) -> None:
        self.graph.curve.setPen(color=tokens.success, width=3)


class BeamPanel(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.rows: list[BeamRow] = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(240)
        self.timer.timeout.connect(self.compute)
        self.task: TaskHandle[Beam] | None = None
        ctx.events.task_finished.connect(self.finished)
        self.plots: dict[str, BeamPlot] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.inputs = Card()
        layout.addWidget(self.inputs)
        top = QHBoxLayout()
        label = plain_label(ctx.t("beam.length"))
        label.setObjectName("CardTitle")
        top.addWidget(label)
        self.length = text_field()
        self.length.setAccessibleName(label.text())
        self.length.textChanged.connect(self.invalidate)
        top.addWidget(self.length, 1)
        self.add = secondary_button(ctx.t("beam.add"), self.add_row)
        self.remove = secondary_button(ctx.t("mech.remove"), self.remove_row)
        self.clear = secondary_button(ctx.t("mech.clear"), self.reset)
        self.example = primary_button(ctx.t("mech.example"), self.load_example)
        for button in (self.add, self.remove, self.clear, self.example):
            top.addWidget(button)
        self.inputs.body.addLayout(top)
        tools = QHBoxLayout()
        self.tool = QComboBox()
        self.tool.addItem(ctx.t("beam.move"), "")
        self.tool.setAccessibleName(ctx.t("beam.mode"))
        for k in KINDS:
            self.tool.addItem(ctx.t("beam.place", kind=ctx.t("beam." + k)), k)
        tools.addWidget(self.tool, 1)
        self.undo = secondary_button(ctx.t("beam.undo"), self.undo_edit)
        self.redo = secondary_button(ctx.t("beam.redo"), self.redo_edit)
        self.details = secondary_button(ctx.t("beam.details"))
        self.details.setCheckable(True)
        for control in (self.details, self.undo, self.redo):
            tools.addWidget(control)
        self.inputs.body.addLayout(tools)
        self.canvas = BeamCanvas(ctx)
        self.tool.currentIndexChanged.connect(self.change_tool)
        self.canvas.placed.connect(self.place)
        self.canvas.moved.connect(self.move_entry)
        self.canvas.removed.connect(self.delete_entry)
        self.canvas.undo_requested.connect(self.undo_edit)
        self.canvas.redo_requested.connect(self.redo_edit)
        self.inputs.body.addWidget(self.canvas)
        self.table = QWidget()
        self.form = QVBoxLayout(self.table)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.inputs.body.addWidget(self.table)
        self.details.toggled.connect(self.table.setVisible)
        self.table.hide()
        self.past: list[Snapshot] = []
        self.future: list[Snapshot] = []
        self.previous: Snapshot = ("", [])
        self.updating = False
        self.last_edit: QWidget | None = None
        sign = plain_label(ctx.t("beam.sign"))
        sign.setObjectName("Secondary")
        sign.setWordWrap(True)
        self.inputs.body.addWidget(sign)
        self.status = plain_label()
        self.status.setWordWrap(True)
        self.inputs.body.addWidget(self.status)
        self.reactions = plain_label()
        self.reactions.setWordWrap(True)
        self.reactions.setObjectName("EmptyTitle")
        self.inputs.body.addWidget(self.reactions)
        self.grid = QGridLayout()
        layout.addLayout(self.grid)
        self.reset()

    def reset(self) -> None:
        self.tool.setCurrentIndex(0)
        self.details.setChecked(False)
        self.populate("", [])

    def load_example(self) -> None:
        self.tool.setCurrentIndex(0)
        self.details.setChecked(False)
        self.populate(
            "4", [("pin", "0", "", ""), ("roller", "4", "", ""), ("force", "2", "0", "-10 kN")]
        )
        self.compute()

    def entries(self) -> list[Entry]:
        return [r.entry() for r in self.rows]

    def change_tool(self) -> None:
        self.canvas.tool = str(self.tool.currentData())
        self.canvas.setCursor(
            Qt.CursorShape.CrossCursor if self.canvas.tool else Qt.CursorShape.OpenHandCursor
        )

    def place(self, kind: str, x: float) -> None:
        if len(self.rows) >= 24:
            return
        pos = self.coordinate(x)
        entry: Entry = (kind, pos, "0" if kind == "force" else "", "")
        self.populate(self.length.text(), [*self.entries(), entry])
        self.canvas.selected = len(self.rows) - 1
        self.tool.setCurrentIndex(0)
        if kind in FIELDS:
            self.details.setChecked(True)
            row = self.rows[-1]
            (row.b if kind == "force" else row.a).setFocus()

    def coordinate(self, value: float) -> str:
        s = f"{value:.15g}"
        return s.replace(".", ",") if self.ctx.services.translator.language == "fr" else s

    def move_entry(self, index: int, x: float) -> None:
        entries = self.entries()
        if not 0 <= index < len(entries):
            return
        kind, _, a, b = entries[index]
        entries[index] = (kind, self.coordinate(x), a, b)
        self.populate(self.length.text(), entries)
        self.canvas.selected = index
        self.canvas.setFocus()

    def delete_entry(self, index: int) -> None:
        entries = self.entries()
        if 0 <= index < len(entries):
            entries.pop(index)
            self.populate(self.length.text(), entries)

    def undo_edit(self) -> None:
        if self.past:
            self.future.append(self.previous)
            self.populate(*self.past.pop(), restore=True)

    def redo_edit(self) -> None:
        if self.future:
            self.past.append(self.previous)
            self.populate(*self.future.pop(), restore=True)

    def populate(self, length: str, entries: list[Entry], *, restore: bool = False) -> None:
        self.updating = True
        self.last_edit = None
        self.canvas.selected = -1
        for row in self.rows:
            self.form.removeWidget(row)
            row.hide()
            row.deleteLater()
        self.rows.clear()
        self.length.setText(length)
        for entry in entries:
            row = BeamRow(self.ctx, entry, self.invalidate)
            self.rows.append(row)
            self.form.addWidget(row)
        self.remove.setEnabled(bool(entries))
        self.add.setEnabled(len(entries) < 24)
        self.tool.setEnabled(len(entries) < 24)
        if len(entries) >= 24:
            self.tool.setCurrentIndex(0)
        if restore:
            self.previous = (length, entries)
        self.updating = False
        self.invalidate()

    def add_row(self) -> None:
        kind = self.canvas.tool or "force"
        self.tool.setCurrentIndex(0)
        self.details.setChecked(True)
        self.populate(self.length.text(), [*self.entries(), (kind, "", "", "")])
        self.rows[-1].kind.setFocus()

    def remove_row(self) -> None:
        self.populate(self.length.text(), self.entries()[:-1])

    def invalidate(self) -> None:
        if self.updating:
            return
        state = (self.length.text(), self.entries())
        if state != self.previous:
            field = self.focusWidget()
            if (
                not isinstance(field, QLineEdit)
                or not field.hasFocus()
                or field is not self.last_edit
            ):
                self.past.append(self.previous)
                self.past = self.past[-100:]
            self.last_edit = field
            self.future.clear()
            self.previous = state
        self.undo.setEnabled(bool(self.past))
        self.redo.setEnabled(bool(self.future))
        self.canvas.sync(*state)
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        for plot in self.plots.values():
            plot.hide()
        self.reactions.clear()
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("beam.start"))
        if self.length.text().strip() and all(
            all(v.strip() for v in e[1 : 2 + len(FIELDS.get(e[0], ()))]) for e in self.entries()
        ):
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        length, entries = self.length.text(), self.entries()

        def run(task: TaskContext) -> Beam:
            task.check_cancelled()
            return parse_beam(length, entries)

        self.status.setText(self.ctx.t("mech.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("beam.title"), run)

    def number(self, value: float) -> str:
        s = f"{value:.8g}"
        return s.replace(".", ",") if self.ctx.services.translator.language == "fr" else s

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
        result = job.result()
        self.status.setText(self.ctx.t("beam.solved"))
        set_tone(self.status, "success")
        self.reactions.setText(
            "    ·    ".join(
                self.ctx.t(
                    "beam.reaction",
                    x=self.number(r.x),
                    fx=self.number(r.fx / 1000),
                    fy=self.number(r.fy / 1000),
                    m=self.number(r.couple / 1000),
                )
                for r in result.reactions
            )
        )
        for index, key in enumerate(PLOTS):
            unit = "kN·m" if key == "m" else "kN"
            if key not in self.plots:
                card = BeamPlot(
                    self.ctx,
                    "beam-" + key,
                    self.ctx.t("beam." + key),
                    "x (m)",
                    key.upper() + " (" + unit + ")",
                )
                self.plots[key] = card
                self.grid.addWidget(card, index // 2, index % 2, 1, 2 if index == 2 else 1)
            card = self.plots[key]
            peak, x = result.peak(key)
            card.caption.setText(
                self.ctx.t("beam.peak", value=self.number(peak / 1000), unit=unit, x=self.number(x))
            )
            card.graph.set_series(
                [s.x for s in result.samples], [getattr(s, key) / 1000 for s in result.samples]
            )
            card.show()
