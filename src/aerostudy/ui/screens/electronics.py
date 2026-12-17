"""Circuit lab. The editable netlist and all computations stay local."""

import re
from cmath import phase
from collections.abc import Callable
from math import degrees

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QScrollArea,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.electronics.ac import AC, analyze, resonance
from aerostudy.electronics.dc import Branch, CircuitError, OperatingPoint, solve
from aerostudy.electronics.diodes import Bias, bias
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
from aerostudy.ui.screens.plot_card import PlotCard
from aerostudy.ui.screens.transient import TransientPanel
from aerostudy.ui.theme import Tokens

UNITS = {"R": "Ω", "I": "A", "V": "V", "C": "F", "L": "H"}
NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
EXAMPLE = "V1 in 0 12 V\nR1 in out 1 kΩ\nR2 out 0 2 kΩ"


AC_EXAMPLE = "V1 in 0 1 V\nR1 in out 1 kΩ\nC1 out 0 1 µF"
type Analysis = tuple[list[Branch], OperatingPoint | AC]


def parse_netlist(text: str, angles: dict[str, float] | None = None) -> list[Branch]:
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
                unit = "V" if kind in ("D", "Z") and angles is None else UNITS[kind]
                (raw,) = rest
                if angles is not None and "@" in raw:
                    raw, angle = raw.split("@")
                    angles[name] = float(angle.strip().replace(",", "."))
                raw = raw.strip()
                value = (
                    float(raw.replace(",", ".")) if NUMBER.fullmatch(raw) else parse_si(raw, unit)
                )
        except (UnitError, KeyError, ValueError) as exc:
            raise CircuitError("Invalid netlist line", message_key="dc.line", line=i) from exc
        parts.append(Branch(name, a, b, value))
    return parts


def calculate(
    text: str, output: str, frequency: str | None = None, check: Callable[[], None] | None = None
) -> Analysis:
    angles: dict[str, float] = {}
    parts = parse_netlist(text, angles if frequency is not None else None)
    nodes = output.split()
    if nodes and len(nodes) != 2:
        raise CircuitError("Expected two output nodes", message_key="dc.port")
    port = (nodes[0], nodes[1]) if nodes else None
    if frequency is None:
        if any(p.kind in ("D", "Z") for p in parts):
            if port:
                raise CircuitError("Nonlinear output", message_key="diode.port")
            return parts, bias(parts, check)
        return parts, solve(parts, port)
    try:
        hz = (
            float(frequency.replace(",", "."))
            if NUMBER.fullmatch(frequency)
            else parse_si(frequency, "Hz")
        )
    except (UnitError, ValueError) as exc:
        raise CircuitError("Invalid frequency", message_key="ac.frequencyError") from exc
    return parts, analyze(parts, hz, port, angles)


class ElectronicsScreen(QScrollArea):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Analysis] | None = None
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
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.addTab(ctx.t("ac.dc"))
        self.tabs.addTab(ctx.t("ac.tab"))
        self.ac = False
        self.saved: dict[bool, tuple[str, str]] = {}
        self.charts: dict[str, PlotCard] = {}
        self.tabs.addTab(ctx.t("step.title"))
        layout.addWidget(self.tabs)
        self.transient = TransientPanel(ctx)
        self.transient.hide()
        layout.addWidget(self.transient)
        self.linear = QWidget()
        layout.addWidget(self.linear)
        layout.addStretch()
        layout = QVBoxLayout(self.linear)
        layout.setContentsMargins(0, 0, 0, 0)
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
        self.frequency = text_field(ctx.t("ac.hz"))
        self.frequency.setAccessibleName(ctx.t("ac.hz"))
        self.frequency.hide()
        self.frequency.textChanged.connect(self.invalidate)
        frow = QHBoxLayout()
        self.frequency_label = plain_label(ctx.t("ac.hz"))
        self.frequency_label.hide()
        frow.addWidget(self.frequency_label)
        frow.addWidget(self.frequency, 1)
        inputs.body.addLayout(frow)
        buttons = QHBoxLayout()
        self.clear = secondary_button(ctx.t("dc.clear"), self.reset)
        self.example = primary_button(ctx.t("dc.example"), self.load_example)
        buttons.addWidget(self.clear)
        buttons.addWidget(self.example, 1)
        inputs.body.addLayout(buttons)
        self.diode_example = secondary_button(ctx.t("diode.example"), self.load_diode)
        inputs.body.addWidget(self.diode_example)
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
        self.plots = QHBoxLayout()
        layout.addLayout(self.plots)
        model = Card(ctx.t("dc.convention"))
        self.rules = plain_label(ctx.t("dc.model"))
        self.rules.setWordWrap(True)
        model.body.addWidget(self.rules)
        layout.addWidget(model)
        layout.addStretch()
        self.tabs.currentChanged.connect(self.switch_mode)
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

    def switch_mode(self) -> None:
        transient = self.tabs.currentIndex() == 2
        self.transient.setVisible(transient)
        self.linear.setVisible(not transient)
        self.verticalScrollBar().setValue(0)
        if transient:
            return
        self.saved[self.ac] = (self.netlist.toPlainText(), self.port.text())
        self.ac = self.tabs.currentIndex() == 1
        self.diode_example.setVisible(not self.ac)
        self.frequency_label.setVisible(self.ac)
        self.frequency.setVisible(self.ac)
        self.netlist.setFixedHeight(110 if self.ac else 150)
        mode = "ac." if self.ac else "dc."
        self.hint.setText(self.ctx.t(mode + "help"))
        self.rules.setText(self.ctx.t(mode + "model"))
        self.example.setText(self.ctx.t(mode + "example"))
        for card, key in ((self.flow, "branches"), (self.network, "equivalent")):
            if card.title_label:
                card.title_label.setText(self.ctx.t(mode + key))
        text, output = self.saved.get(self.ac, ("", ""))
        self.netlist.setPlainText(text)
        self.port.setText(output)
        self.invalidate()
        self.verticalScrollBar().setValue(0)

    def reset(self) -> None:
        if self.ac:
            self.frequency.clear()
        self.netlist.clear()
        self.port.clear()
        self.netlist.setFocus()

    def load_diode(self) -> None:
        self.netlist.setPlainText("V1 in 0 12 V\nR1 in out 1 kΩ\nZ1 0 out 5.1 V")
        self.port.clear()
        self.compute()

    def load_example(self) -> None:
        if self.ac:
            self.frequency.setText(
                "159,154943 Hz"
                if self.ctx.services.translator.language == "fr"
                else "159.154943 Hz"
            )
        self.netlist.setPlainText(AC_EXAMPLE if self.ac else EXAMPLE)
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
        for card in self.charts.values():
            card.hide()
        self.flow.hide()
        self.network.hide()
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("ac.start" if self.ac else "dc.start"))
        if self.netlist.toPlainText().strip():
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        text, output = self.netlist.toPlainText(), self.port.text()

        frequency = self.frequency.text().strip() if self.ac else None

        def run(task: TaskContext) -> Analysis:
            task.check_cancelled()
            return calculate(text, output, frequency, task.check_cancelled)

        self.status.setText(self.ctx.t("dc.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("dc.title"), run)

    def format_value(self, x: float, unit: str) -> str:
        if unit == "°" and abs(x) < 1e-10:
            x = 0.0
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
        if isinstance(dc, AC):
            self.show_ac(parts, dc)
            return
        self.status.setText(self.ctx.t("dc.done"))
        self.nodes.setText("    ·    ".join(f"{n} = {fmt(v, 'V')}" for n, v in dc.volts.items()))
        states = (
            {name: "   ·   " + self.ctx.t("diode." + state) for name, state in dc.states.items()}
            if isinstance(dc, Bias)
            else {}
        )
        self.branches.setText(
            "\n".join(
                f"{p.name}    {p.a} → {p.b}     "
                f"{fmt(dc.amps[p.name], 'A')}    ·    {fmt(dc.watts[p.name], 'W')}"
                f"{states.get(p.name, '')}"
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

    def show_ac(self, parts: list[Branch], ac: AC) -> None:
        def phasor(z: complex, unit: str) -> str:
            mag = self.format_value(abs(z), unit)
            return (
                mag + " ∠ " + self.format_value(degrees(phase(z)), "°").replace(" °", "°")
                if z
                else mag
            )

        status = self.ctx.t("ac.done", frequency=self.format_value(ac.hz, "Hz"))
        coils = [p.value for p in parts if p.kind == "L"]
        caps = [p.value for p in parts if p.kind == "C"]
        if len(coils) == len(caps) == 1:
            status += "    ·    " + self.ctx.t(
                "ac.lc", frequency=self.format_value(resonance(coils[0], caps[0]), "Hz")
            )
        self.status.setText(status)
        self.nodes.setText("    ·    ".join(f"{n} = {phasor(v, 'V')}" for n, v in ac.volts.items()))
        self.branches.setText(
            "\n".join(f"{p.name}   {p.a} → {p.b}     {phasor(ac.amps[p.name], 'A')}" for p in parts)
        )
        self.flow.show()
        if ac.bode:
            series = ac.bode
            for key, unit, values in (("gain", "dB", series.gain), ("phase", "°", series.phase)):
                if key not in self.charts:
                    card = PlotCard(
                        self.ctx, "bode-" + key, self.ctx.t("ac." + key), "f (Hz)", unit
                    )
                    card.graph.plot.setLogMode(x=True, y=False)
                    self.plots.addWidget(card, 1)
                    self.charts[key] = card
                card = self.charts[key]
                card.graph.set_series(series.hz, values)
                card.show()
            i = len(series.hz) // 2
            gain = self.format_value(series.gain[i], "dB")
            angle = self.format_value(series.phase[i], "°").replace(" °", "°")
            self.equivalent.setText(gain + "    ·    " + angle)
            self.network.show()
