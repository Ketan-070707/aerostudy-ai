"""Step inputs and comparison of analytical and numerical series responses."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QSlider, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.electronics.dc import CircuitError
from aerostudy.electronics.transient import Response, step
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

UNITS = {"E": "V", "R": "Ω", "L": "H", "C": "F"}
EXAMPLE = {"E": "12", "R": "100", "L": "10 mH", "C": "1 µF"}


def evaluate(fields: dict[str, str]) -> Response:
    values: dict[str, float] = {}
    for key, text in fields.items():
        try:
            values[key] = (
                float(text.replace(",", "."))
                if text.isascii() and text[-1] in "0123456789.,"
                else parse_si(text, UNITS[key])
            )
        except (UnitError, ValueError) as exc:
            raise CircuitError("Invalid step quantity", message_key="step.invalid") from exc
    return step(values["E"], values["R"], inductance=values.get("L"), capacitance=values.get("C"))


class TransientPanel(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Response] | None = None
        self.response: Response | None = None
        self.charts: list[PlotCard] = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(240)
        self.timer.timeout.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        top = QHBoxLayout()
        layout.addLayout(top)
        inputs = Card(ctx.t("step.source"))
        top.addWidget(inputs, 1)
        self.form = QFormLayout()
        inputs.body.addLayout(self.form)
        self.kind = QComboBox()
        self.kind.addItems(["RC", "RL", "RLC"])
        self.kind.setAccessibleName(ctx.t("step.series"))
        self.form.addRow(ctx.t("step.series"), self.kind)
        self.fields = {key: text_field() for key in UNITS}
        for key, field in self.fields.items():
            label = ctx.t("step." + key) + " (" + UNITS[key] + ")"
            field.setAccessibleName(label)
            self.form.addRow(label, field)
            field.textChanged.connect(self.invalidate)
        buttons = QHBoxLayout()
        self.clear = secondary_button(ctx.t("dc.clear"), self.reset)
        self.example = primary_button(ctx.t("step.example"), self.load_example)
        buttons.addWidget(self.clear)
        buttons.addWidget(self.example, 1)
        inputs.body.addLayout(buttons)
        output = Card(ctx.t("step.compare"))
        top.addWidget(output, 1)
        self.method = QComboBox()
        self.method.setAccessibleName(ctx.t("step.compare"))
        self.method.addItems([ctx.t("step.exact"), ctx.t("step.numeric")])
        self.method.currentIndexChanged.connect(self.display)
        output.body.addWidget(self.method)
        self.status = plain_label()
        self.status.setWordWrap(True)
        output.body.addWidget(self.status)
        self.reading = plain_label()
        self.reading.setWordWrap(True)
        self.reading.setObjectName("EmptyTitle")
        output.body.addWidget(self.reading)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName(ctx.t("step.time"))
        self.slider.valueChanged.connect(self.read)
        output.body.addWidget(self.slider)
        self.hint = plain_label()
        self.hint.setObjectName("Secondary")
        self.hint.setWordWrap(True)
        output.body.addWidget(self.hint)
        output.body.addStretch()
        self.plots = QHBoxLayout()
        layout.addLayout(self.plots)
        model = Card(ctx.t("dc.convention"))
        self.rules = plain_label()
        self.rules.setWordWrap(True)
        model.body.addWidget(self.rules)
        layout.addWidget(model)
        self.kind.currentIndexChanged.connect(self.configure)
        self.configure()

    def configure(self) -> None:
        self.active = "E" + self.kind.currentText()
        for key, field in self.fields.items():
            self.form.setRowVisible(field, key in self.active)
        self.rules.setText(
            self.ctx.t("step." + self.kind.currentText()) + "\n" + self.ctx.t("step.limits")
        )
        self.invalidate()

    def reset(self) -> None:
        for field in self.fields.values():
            field.clear()

    def load_example(self) -> None:
        for k in self.active:
            self.fields[k].setText(EXAMPLE[k])
        self.invalidate()
        self.compute()

    def invalidate(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        self.response = None
        self.slider.setEnabled(False)
        self.reading.clear()
        self.hint.clear()
        for chart in self.charts:
            chart.hide()
        self.status.setText(self.ctx.t("step.start"))
        set_tone(self.status, "secondary")
        if all(self.fields[k].text().strip() for k in self.active):
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        fields = {k: self.fields[k].text().strip() for k in self.active}

        def run(task: TaskContext) -> Response:
            task.check_cancelled()
            return evaluate(fields)

        self.status.setText(self.ctx.t("dc.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("step.title"), run)

    def format_number(self, x: float) -> str:
        s = f"{x:.6g}"
        return s.replace(".", ",") if self.ctx.services.translator.language == "fr" else s

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        r = self.response = job.result()
        info = "τ = " + self.format_number(r.scale_s) + " s"
        if r.damping is not None:
            info = (
                "√(LC) = "
                + self.format_number(r.scale_s)
                + " s    ·    ζ = "
                + self.format_number(r.damping)
            )
        set_tone(self.status, "success")
        self.status.setText(info)
        self.slider.setRange(0, len(r.seconds) - 1)
        self.slider.setValue(r.seconds.index(r.scale_s))
        self.slider.setEnabled(True)
        self.display()

    def display(self) -> None:
        r = self.response
        if not r:
            return
        if not self.charts:
            for name, unit in (("voltage", "U (V)"), ("current", "I (A)")):
                chart = PlotCard(
                    self.ctx, "step-" + name, self.ctx.t("step." + name), "t (s)", unit
                )
                self.plots.addWidget(chart, 1)
                self.charts.append(chart)
        data = (
            (r.numeric_volts, r.numeric_amps) if self.method.currentIndex() else (r.volts, r.amps)
        )
        for chart, values in zip(self.charts, data, strict=True):
            chart.graph.set_series(r.seconds, values)
            chart.show()
        self.read()

    def read(self) -> None:
        r = self.response
        if r is None:
            return
        i = self.slider.value()
        fmt = self.format_number
        u, a = (
            (r.numeric_volts, r.numeric_amps) if self.method.currentIndex() else (r.volts, r.amps)
        )
        label = "UL" if self.kind.currentText() == "RL" else "UC"
        self.reading.setText(
            f"t = {fmt(r.seconds[i])} s\n{label} = {fmt(u[i])} V    ·    I = {fmt(a[i])} A"
        )
        self.hint.setText(
            self.ctx.t(
                "step.error",
                v=fmt(abs(r.volts[i] - r.numeric_volts[i])),
                i=fmt(abs(r.amps[i] - r.numeric_amps[i])),
            )
        )
