"""Linear circuit lab. The editable netlist and all computations stay local."""

import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.electronics.dc import Branch, CircuitError, OperatingPoint, solve
from aerostudy.mathematics.units import UnitError, parse_si
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.theme import Tokens

UNITS = {"R": "Ω", "I": "A", "V": "V", "C": "F", "L": "H"}
NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
EXAMPLE = "V1 in 0 12 V\nR1 in out 1 kΩ\nR2 out 0 2 kΩ"


def parse_netlist(text: str) -> list[Branch]:
    if len(text) > 8192:
        raise CircuitError("Netlist too long")
    parts: list[Branch] = []
    for i, line in enumerate(text.splitlines(), 1):
        tokens = line.split(maxsplit=3)
        if not tokens:
            continue
        try:
            name, a, b, *rest = tokens
            kind = name[0].upper()
            if kind == "W" and not rest:
                value = 0.0
            else:
                unit = UNITS[kind]
                (raw,) = rest
                raw = raw.strip()
                value = (
                    float(raw.replace(",", ".")) if NUMBER.fullmatch(raw) else parse_si(raw, unit)
                )
        except (UnitError, KeyError, ValueError) as exc:
            raise CircuitError("Invalid netlist line", message_key="dc.line", line=i) from exc
        parts.append(Branch(name, a, b, value))
    return parts


def calculate(text: str, output: str) -> tuple[list[Branch], OperatingPoint]:
    parts = parse_netlist(text)
    nodes = output.split()
    if nodes and len(nodes) != 2:
        raise CircuitError("Expected two output nodes", message_key="dc.port")
    return parts, solve(parts, (nodes[0], nodes[1]) if nodes else None)


class ElectronicsScreen(QScrollArea):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[tuple[list[Branch], OperatingPoint]] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(260)
        self.timer.timeout.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        self.setWidgetResizable(True)
        page = QWidget()
        self.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(16)
        layout.addLayout(row)
        inputs = Card(ctx.t("dc.circuit"))
        row.addWidget(inputs, 4)
        self.hint = plain_label(ctx.t("dc.help"))
        self.hint.setWordWrap(True)
        self.hint.setObjectName("Secondary")
        inputs.body.addWidget(self.hint)
        self.netlist = QPlainTextEdit()
        self.netlist.setAccessibleName(ctx.t("dc.circuit"))
        self.netlist.setFixedHeight(150)
        self.netlist.setTabChangesFocus(True)
        self.netlist.setPlaceholderText(ctx.t("dc.placeholder"))
        inputs.body.addWidget(self.netlist)
        inputs.body.addWidget(plain_label(ctx.t("dc.output")))
        self.port = text_field(ctx.t("dc.optional"))
        self.port.setAccessibleName(ctx.t("dc.output"))
        inputs.body.addWidget(self.port)
        buttons = QHBoxLayout()
        self.clear = secondary_button(ctx.t("dc.clear"), self.reset)
        self.example = primary_button(ctx.t("dc.example"), self.load_example)
        buttons.addWidget(self.clear)
        buttons.addWidget(self.example, 1)
        inputs.body.addLayout(buttons)
        inputs.body.addStretch()

        right = QVBoxLayout()
        right.setSpacing(14)
        row.addLayout(right, 5)
        results = Card(ctx.t("dc.nodes"))
        right.addWidget(results)
        self.status = plain_label()
        self.status.setWordWrap(True)
        results.body.addWidget(self.status)
        self.nodes = self.readout(results, "EmptyTitle")
        self.network = Card(ctx.t("dc.equivalent"))
        right.addWidget(self.network)
        self.equivalent = self.readout(self.network, "EmptyTitle")
        self.flow = Card(ctx.t("dc.branches"))
        right.addWidget(self.flow)
        self.branches = self.readout(self.flow, "")
        right.addStretch()
        model = Card(ctx.t("dc.convention"))
        self.rules = plain_label(ctx.t("dc.model"))
        self.rules.setWordWrap(True)
        model.body.addWidget(self.rules)
        layout.addWidget(model)
        layout.addStretch()
        self.netlist.textChanged.connect(self.invalidate)
        self.port.textChanged.connect(self.invalidate)
        ctx.theme.changed.connect(self.apply_theme)
        self.apply_theme(ctx.theme.tokens)
        self.invalidate()

    @staticmethod
    def readout(card: Card, style: str) -> QLabel:
        label = plain_label()
        label.setObjectName(style)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card.body.addWidget(label)
        return label

    def apply_theme(self, t: Tokens) -> None:
        self.netlist.setStyleSheet(
            f"QPlainTextEdit {{background:{t.bg_elevated};color:{t.text_primary};"
            f"border: 1px solid {t.border}; border-radius: 8px; padding: 8px; "
            "font-family: Consolas; font-size: 15px;}"
            f"QPlainTextEdit:focus {{border: 1px solid {t.accent};}}"
        )

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("dc.title"), self.ctx.t("dc.subtitle")

    def reset(self) -> None:
        self.netlist.clear()
        self.port.clear()
        self.netlist.setFocus()

    def load_example(self) -> None:
        self.netlist.setPlainText(EXAMPLE)
        self.port.setText("out 0")
        self.compute()

    def invalidate(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        self.nodes.clear()
        self.equivalent.clear()
        self.branches.clear()
        self.flow.hide()
        self.network.hide()
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("dc.start"))
        if self.netlist.toPlainText().strip():
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        text, output = self.netlist.toPlainText(), self.port.text()

        def run(task: TaskContext) -> tuple[list[Branch], OperatingPoint]:
            task.check_cancelled()
            return calculate(text, output)

        self.status.setText(self.ctx.t("dc.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("dc.title"), run)

    def format_value(self, x: float, unit: str) -> str:
        if unit in ("W", "A") and 0 < abs(x) < 1:
            unit = "m" + unit
            x *= 1000
        s = f"{x:.6g}"
        if self.ctx.services.translator.language == "fr":
            s = s.replace(".", ",")
        return s + " " + unit

    def finished(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(
                self.ctx.t(event.message_key or "error.generic", **dict(event.params))
            )
            return
        parts, dc = job.result()
        fmt = self.format_value
        set_tone(self.status, "success")
        self.status.setText(self.ctx.t("dc.done"))
        self.nodes.setText("    ·    ".join(f"{n} = {fmt(v, 'V')}" for n, v in dc.volts.items()))
        self.branches.setText(
            "\n".join(
                f"{p.name}    {p.a} → {p.b}     "
                f"{fmt(dc.amps[p.name], 'A')}    ·    {fmt(dc.watts[p.name], 'W')}"
                for p in parts
            )
        )
        self.flow.show()
        if dc.port:
            eq = dc.port
            current = fmt(eq.norton, "A") if eq.norton is not None else self.ctx.t("dc.ideal")
            self.equivalent.setText(
                f"Uth = {fmt(eq.voltage, 'V')}    ·    "
                f"Rth = {fmt(eq.resistance, 'Ω')}\nIN = {current}"
            )
            self.network.show()
