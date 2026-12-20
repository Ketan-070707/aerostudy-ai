"""Section properties and separate loading cases for the mechanics lab."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mechanics.statics import StaticsError
from aerostudy.mechanics.strength import StrengthError, circle, flanged, rectangle
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.statics_forms import scalar_si

SIGMA = "σ"  # noqa: RUF001 - conventional normal stress symbol
SHAPES: dict[str, tuple[str, ...]] = {
    "rect": ("width", "height"),
    "round": ("d",),
    "tube": ("d", "inner"),
    "i": ("width", "height", "web", "flange"),
    "tee": ("width", "height", "web", "flange"),
}
CASES: dict[str, tuple[str, ...]] = {
    "geometry": (),
    "axial": ("force", "length", "e"),
    "shear": ("shearForce",),
    "bending": ("moment", "y"),
    "torsion": ("torque", "length", "g", "r"),
}
FIELDS = {
    "width": ("mm", "50"),
    "height": ("mm", "100"),
    "web": ("mm", "5"),
    "flange": ("mm", "10"),
    "d": ("mm", "10"),
    "inner": ("mm", "20"),
    "force": ("N", "10 kN"),
    "length": ("m", "2"),
    "e": ("GPa", "200"),
    "shearForce": ("N", "5 kN"),
    "moment": ("N·m", "10 kN·m"),
    "y": ("mm", "50"),
    "torque": ("N·m", "100"),
    "g": ("GPa", "80"),
    "r": ("mm", "20"),
}


def evaluate(shape: str, case: str, fields: dict[str, str], french: bool) -> tuple[str, str]:
    def number(x: float) -> str:
        s = f"{x:.6g}"
        return s.replace(".", ",") if french else s

    values: dict[str, float] = {}
    for key, text in fields.items():
        unit = FIELDS[key][0]
        si = {"mm": "m", "GPa": "Pa"}.get(unit, unit)
        try:
            values[key] = float(scalar_si(text, si, unit))
        except StaticsError as exc:
            raise StrengthError("Invalid input") from exc
    if shape == "rect":
        section = rectangle(values["width"], values["height"])
    elif shape in ("round", "tube"):
        if shape == "tube" and values["inner"] <= 0:
            raise StrengthError("Nonpositive inner diameter", message_key="strength.bore")
        section = circle(values["d"], values.get("inner", 0))
    else:
        section = flanged(
            values["width"], values["height"], values["web"], values["flange"], dual=shape == "i"
        )
    props = [
        f"S = {number(section.area * 1e6)} mm²",
        f"yG = {number(section.center * 1000)} mm",
        f"Ix = {number(section.ix * 1e12)} mm⁴",
        f"Iy = {number(section.iy * 1e12)} mm⁴",
    ]
    if section.bore_radius is not None:
        props.append(f"I₀ = {number((section.ix + section.iy) * 1e12)} mm⁴")
    result = ""
    if case == "axial":
        stress, extension = section.axial(values["force"], values["length"], values["e"])
        result = f"{SIGMA} = {number(stress / 1e6)} MPa\nΔL = {number(extension * 1000)} mm"
    elif case == "shear":
        result = f"τ = {number(section.shear(values['shearForce']) / 1e6)} MPa"
    elif case == "bending":
        result = f"{SIGMA} = {number(section.bending(values['moment'], values['y']) / 1e6)} MPa"
    elif case == "torsion":
        tau, angle = section.torsion(values["torque"], values["length"], values["g"], values["r"])
        result = f"τ = {number(tau / 1e6)} MPa\nθ = {number(angle)} rad"
    return "\n".join(props), result


class StrengthPanel(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[tuple[str, str]] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(220)
        self.timer.timeout.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        inputs = Card(ctx.t("strength.inputs"))
        layout.addWidget(inputs, 1)
        self.form = QFormLayout()
        inputs.body.addLayout(self.form)
        self.shape = QComboBox()
        self.case = QComboBox()
        for combo, choices, key in ((self.shape, SHAPES, "shape"), (self.case, CASES, "case")):
            combo.setAccessibleName(ctx.t("strength." + key))
            for choice in choices:
                combo.addItem(ctx.t("strength." + choice), choice)
            combo.setCurrentIndex(1)
            self.form.addRow(ctx.t("strength." + key), combo)
        self.fields = {key: text_field() for key in FIELDS}
        for key, field in self.fields.items():
            label = ctx.t("strength." + key) + " (" + FIELDS[key][0] + ")"
            field.setAccessibleName(label)
            self.form.addRow(label, field)
            field.textChanged.connect(self.invalidate)
        buttons = QHBoxLayout()
        self.clear = secondary_button(ctx.t("mech.clear"), self.reset)
        self.example = primary_button(ctx.t("mech.example"), self.load_example)
        buttons.addWidget(self.clear)
        buttons.addWidget(self.example, 1)
        inputs.body.addLayout(buttons)
        inputs.body.addStretch()
        results = QVBoxLayout()
        layout.addLayout(results, 1)
        output = Card(ctx.t("mech.results"))
        results.addWidget(output)
        self.status = plain_label()
        self.status.setWordWrap(True)
        output.body.addWidget(self.status)
        self.result = plain_label()
        self.properties = plain_label()
        for label, name in [(self.result, "KpiValue"), (self.properties, "EmptyTitle")]:
            label.setObjectName(name)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            output.body.addWidget(label)
        model = Card(ctx.t("mech.model"))
        results.addWidget(model)
        self.formula = plain_label()
        self.formula.setWordWrap(True)
        model.body.addWidget(self.formula)
        hint = plain_label(ctx.t("strength.limits"))
        hint.setWordWrap(True)
        hint.setObjectName("Secondary")
        model.body.addWidget(hint)
        results.addStretch()
        self.shape.currentIndexChanged.connect(self.configure)
        self.case.currentIndexChanged.connect(self.configure)
        self.configure()

    def configure(self) -> None:
        self.profile = str(self.shape.currentData())
        self.mode = str(self.case.currentData())
        self.active = SHAPES[self.profile] + CASES[self.mode]
        for key, field in self.fields.items():
            self.form.setRowVisible(field, key in self.active)
        self.formula.setText(self.ctx.t("strength.formula." + self.mode))
        self.invalidate()

    def reset(self) -> None:
        for field in self.fields.values():
            field.clear()

    def load_example(self) -> None:
        if self.mode == "torsion" and self.profile not in ("round", "tube"):
            self.shape.setCurrentIndex(2)
        for key in self.active:
            value = FIELDS[key][1]
            if key == "d" and (self.profile == "tube" or self.mode == "torsion"):
                value = "40"
            if key == "y" and self.profile != "rect":
                value = "2"
            self.fields[key].setText(value)
        self.invalidate()
        self.compute()

    def invalidate(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        self.result.clear()
        self.properties.clear()
        for label in (self.properties, self.result):
            label.setMinimumHeight(0)
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("strength.start"))
        if self.mode == "torsion" and self.profile not in ("round", "tube"):
            self.status.setText(self.ctx.t("strength.circular"))
            return
        if all(self.fields[k].text().strip() for k in self.active):
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        fields = {k: self.fields[k].text().strip() for k in self.active}
        french = self.ctx.services.translator.language == "fr"
        shape, case = self.profile, self.mode

        def run(task: TaskContext) -> tuple[str, str]:
            task.check_cancelled()
            return evaluate(shape, case, fields, french)

        self.status.setText(self.ctx.t("mech.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("strength.inputs"), run)

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        properties, result = job.result()
        self.properties.setText(properties)
        self.result.setText(result)
        for label in (self.properties, self.result):
            label.setMinimumHeight(label.sizeHint().height())
        self.status.setText(self.ctx.t("strength." + self.mode))
        set_tone(self.status, "success")
