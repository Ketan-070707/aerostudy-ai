"""Analysis and advanced forms for the mathematics lab. Results never survive an input edit."""

from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mathematics.calculus import Result, calculate
from aerostudy.mathematics.tools import compute
from aerostudy.ui.components import Card, plain_label, primary_button, secondary_button, text_field
from aerostudy.ui.context import UiContext
from aerostudy.ui.math_view import MathViewLike, make_math_view, math_available
from aerostudy.ui.science import SciencePlot

# Each example is opt-in and doubles as an input hint.
type Forms = dict[str, tuple[tuple[str, ...], tuple[str, ...]]]
FORMS: Forms = {
    "derivative": (("fx",), ("x² sin(x)",)),
    "primitive": (("fx",), ("x*exp(x)",)),
    "integral": (("fx", "fromX", "toX"), ("sin(x)", "0", "pi")),
    "double": (("fxy", "fromX", "toX", "fromY", "toY"), ("xy", "0", "1", "0", "1")),
    "curve": (("p", "q", "xt", "yt", "fromT", "toT"), ("-y", "x", "cos(t)", "sin(t)", "0", "2pi")),
    "ode1": (("a", "c", "initial", "target"), ("1", "0", "1", "1")),
    "ode2": (("a", "b", "c", "initial", "velocity", "target"), ("0", "1", "0", "0", "1", "pi/2")),
}


ADVANCED: dict[str, Forms] = {
    "functions": {
        "complex": (("complex",), ("(1+i)²",)),
        "roots": (("complex", "order"), ("1", "4")),
        "taylor": (("fx", "center", "degree", "at"), ("exp(x)", "0", "4", "1")),
        "sum": (("power",), ("2",)),
        "geometric": (("first", "ratio"), ("1", "1/2")),
        "simplify": (("fx",), ("sin(x)^2+cos(x)^2",)),
        "trig": (("equation",), ("sin(x)=1/2",)),
    },
    "vectors": {
        "gradient": (("scalar", "point"), ("x²+y²+z²", "1;2;3")),
        "divergence": (("field", "point"), ("x;y;z", "1;2;3")),
        "curl": (("field", "point"), ("-y;x;0", "1;2;3")),
        "dot": (("u", "v"), ("1;2;3", "4;5;6")),
        "cross": (("u", "v"), ("1;0;0", "0;1;0")),
        "rotate2": (("xy", "angle"), ("1;0", "pi/2")),
        "rotate3": (("xyz", "axis", "angle"), ("1;0;0", "0;0;1", "pi/2")),
        "cylindrical": (("xyz",), ("0;2;3",)),
        "spherical": (("xyz",), ("1;1;1",)),
        "fromCyl": (("cyl",), ("2;pi/2;3",)),
        "fromSphere": (("sph",), ("2;0;pi/2",)),
    },
    "numeric": {
        "minimum": (("fx", "fromX", "toX"), ("(x-2)^2+3", "-1", "4")),
        "maximum": (("fx", "fromX", "toX"), ("x^3-3x", "-2", "1")),
        "lagrange": (("nodes", "ordinates", "at"), ("0;1;2", "0;1;4", "3/2")),
        "spline": (("nodes", "ordinates", "at"), ("0;1;2;3", "0;1;0;1", "1/2")),
    },
}


class CalculusPage(QScrollArea):
    def __init__(self, ctx: UiContext, group: str = "calculus") -> None:
        super().__init__()
        self.ctx = ctx
        self.forms = FORMS if group == "calculus" else ADVANCED[group]
        self.advanced = group != "calculus"
        t = ctx.t
        self.task: TaskHandle[Result] | None = None
        self.answer: Result | None = None
        self.renderer: MathViewLike | None = None
        self.browser: QWidget | None = None
        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 18, 24, 24)
        layout.setSpacing(14)
        top = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.setAccessibleName(t("calc.operation"))
        for key in self.forms:
            self.mode.addItem(t("calc." + key), key)
        top.addWidget(self.mode, 1)
        self.example = secondary_button(t("calc.example"), self.load_example)
        top.addWidget(self.example)
        layout.addLayout(top)
        split = QHBoxLayout()
        split.setSpacing(16)
        layout.addLayout(split)
        inputs = Card(t("calc.inputs"))
        split.addWidget(inputs, 1)
        self.hint = plain_label()
        self.hint.setWordWrap(True)
        inputs.body.addWidget(self.hint)
        self.form = QFormLayout()
        self.form.setSpacing(10)
        self.labels = [QLabel() for _ in range(6)]
        self.fields = [text_field() for _ in self.labels]
        for label, field in zip(self.labels, self.fields, strict=True):
            label.setBuddy(field)
            field.setMaxLength(512)
            self.form.addRow(label, field)
            field.textChanged.connect(self.invalidate)
            field.returnPressed.connect(self.compute)
        inputs.body.addLayout(self.form)
        self.run = primary_button(t("math.calculate"), self.compute)
        inputs.body.addWidget(self.run)
        output = Card(t("calc.output"))
        split.addWidget(output, 1)
        self.status = plain_label()
        self.status.setWordWrap(True)
        self.status.setObjectName("Secondary")
        output.body.addWidget(self.status)
        self.formula = QVBoxLayout()
        output.body.addLayout(self.formula)
        self.text = plain_label()
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        output.body.addWidget(self.text)
        self.numbers = plain_label()
        self.numbers.setObjectName("EmptyTitle")
        self.numbers.setWordWrap(True)
        self.numbers.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        output.body.addWidget(self.numbers)
        self.plot: SciencePlot | None = None
        self.plot_area = QVBoxLayout()
        output.body.addLayout(self.plot_area)
        limits = Card(t("calc.limits"))
        self.scope = plain_label()
        self.scope.setWordWrap(True)
        limits.body.addWidget(self.scope)
        layout.addWidget(limits)
        layout.addStretch()
        self.mode.currentIndexChanged.connect(self.configure)
        ctx.events.task_finished.connect(self.finished)
        ctx.theme.changed.connect(self.show_result)
        self.configure()

    @property
    def kind(self) -> str:
        return str(self.mode.currentData())

    def configure(self) -> None:
        names, hints = self.forms[self.kind]
        self.hint.setText(self.ctx.t("calc.hint." + self.kind))
        scope = {"ode1": "ode", "ode2": "ode", "double": "double", "curve": "curve"}.get(
            self.kind, "single"
        )
        if self.advanced:
            scope = self.kind
        self.scope.setText(self.ctx.t("calc.scope." + scope))
        for i, field in enumerate(self.fields):
            field.clear()
            self.form.setRowVisible(i, i < len(names))
            if i < len(names):
                label = self.ctx.t("calc.field." + names[i])
                self.labels[i].setText(label)
                field.setAccessibleName(label)
                field.setPlaceholderText(hints[i])
        self.invalidate()

    def load_example(self) -> None:
        for i, value in enumerate(self.forms[self.kind][1]):
            self.fields[i].setText(value)
        self.fields[0].setFocus()

    def values(self) -> tuple[str, ...]:
        return tuple(self.fields[i].text().strip() for i in range(len(self.forms[self.kind][0])))

    def invalidate(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None
        self.answer = None
        self.run.setEnabled(all(self.values()))
        self.status.setText(self.ctx.t("calc.empty"))
        self.text.clear()
        self.numbers.clear()
        if self.plot is not None:
            self.plot.hide()
        if self.browser is not None:
            self.browser.hide()

    def compute(self) -> None:
        if not self.run.isEnabled():
            return
        kind, values = self.kind, self.values()

        engine = compute if self.advanced else calculate

        def work(task: TaskContext) -> Result:
            task.check_cancelled()
            return engine(kind, *values)

        self.invalidate()
        self.run.setEnabled(False)
        self.status.setText(self.ctx.t("math.busy"))
        self.task = self.ctx.services.tasks.submit(self.mode.currentText(), work)

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        handle = self.task
        self.task = None
        self.run.setEnabled(True)
        if event.state != TaskState.SUCCEEDED:
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        self.answer = handle.result()
        self.status.setText(self.ctx.t("tools.exact" if self.advanced else "calc.exact"))
        self.show_result()

    def show_result(self) -> None:
        result = self.answer
        if result is None:
            return
        if math_available():
            if self.browser is None:
                self.browser = make_math_view(self)
                self.renderer = cast("MathViewLike", self.browser)
                self.formula.addWidget(self.browser)
            self.browser.show()
            if self.renderer:
                self.renderer.show_answer("$$" + result.latex + "$$", self.ctx.theme.tokens)
        else:
            self.text.setText(result.exact)
        if result.decimals:
            self.numbers.setText(self.ctx.t("tools.decimals", value=result.decimals))
        elif result.approximate is not None:
            value = f"{result.approximate:.10g}"
            if result.rk4 is not None:
                self.numbers.setText(
                    self.ctx.t(
                        "calc.check", x=self.values()[-1], value=value, rk=f"{result.rk4:.10g}"
                    )
                )
            else:
                self.numbers.setText(self.ctx.t("calc.decimal", value=value))

        if result.trajectory:
            if self.plot is None:
                self.plot = SciencePlot(self.ctx.theme, "x", "y(x)")
                self.plot.setMinimumHeight(190)
                self.plot_area.addWidget(self.plot)
            self.plot.show()
            self.plot.set_series(
                [x for x, _ in result.trajectory], [y for _, y in result.trajectory]
            )
