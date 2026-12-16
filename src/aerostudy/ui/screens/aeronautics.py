"""Editable ISA and aerodynamic point, calculated off the UI thread in SI."""

import re
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aerostudy.aeronautics.flight import (
    AeronauticsError,
    Atmosphere,
    FlightPoint,
    Forces,
    flight_point,
    isa,
)
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mathematics.units import UnitError, parse_si
from aerostudy.ui.components import (
    Card,
    StatusBadge,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext

_EXAMPLE = {
    "altitude": "0",
    "speed": "65",
    "area": "16.2",
    "chord": "1.5",
    "cl": "0.28",
    "cd": "0.035",
}
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?")
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


@dataclass(frozen=True)
class Reading:
    point: FlightPoint
    reynolds: float | None
    forces: Forces | None


def _quantity(text: str, unit: str, error: str) -> float:
    """Bare numbers use the SI unit printed next to the field."""
    number = _NUMBER.match(text)
    if len(text) > 128 or not number:
        raise AeronauticsError("Invalid numeric input", message_key=error)
    if number.end() == len(text):
        value = float(text.replace(",", "."))
    elif not unit:
        raise AeronauticsError("Expected a coefficient", message_key=error)
    else:
        try:
            value = parse_si(text, unit)
        except UnitError as exc:
            raise AeronauticsError("Invalid quantity", message_key=error) from exc
    # A nonzero mantissa must never be treated as zero airspeed or zero drag.
    if value == 0 and re.search("[1-9]", number.group().lower().partition("e")[0]):
        raise AeronauticsError("Quantity underflow")
    return value


def _calculate(fields: dict[str, str]) -> Atmosphere | Reading:
    altitude = _quantity(fields["altitude"], "m", "aero.invalidAltitude")
    if not fields["speed"]:
        return isa(altitude)
    point = flight_point(
        altitude_m=altitude,
        speed_m_s=_quantity(fields["speed"], "m/s", "aero.invalidSpeed"),
    )
    reynolds = None
    if fields["chord"]:
        reynolds = point.reynolds(_quantity(fields["chord"], "m", "aero.invalidChord"))
    forces = None
    if fields["area"] and fields["cl"] and fields["cd"]:
        forces = point.forces(
            area_m2=_quantity(fields["area"], "m²", "aero.invalidArea"),
            cl=_quantity(fields["cl"], "", "aero.invalidCoefficient"),
            cd=_quantity(fields["cd"], "", "aero.invalidCoefficient"),
        )
    return Reading(point, reynolds, forces)


class AeronauticsScreen(QScrollArea):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Atmosphere | Reading] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(240)
        self.timer.timeout.connect(self.compute)
        self.fields: dict[str, QLineEdit] = {}
        self.values: dict[str, QLabel] = {}
        self.setWidgetResizable(True)
        page = QWidget()
        self.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(14)
        warning = StatusBadge()
        warning.setText(ctx.t("aero.warning"))
        set_tone(warning, "warning")
        layout.addWidget(warning)

        split = QHBoxLayout()
        split.setSpacing(16)
        layout.addLayout(split)
        inputs = Card(ctx.t("aero.inputs"))
        split.addWidget(inputs, 1)
        for key in _EXAMPLE:
            label = plain_label(ctx.t("aero." + key))
            label.setObjectName("Secondary")
            field = text_field()
            label.setBuddy(field)
            field.setAccessibleName(label.text())
            field.textChanged.connect(self.invalidate)
            field.returnPressed.connect(self.compute)
            self.fields[key] = field
            inputs.body.addWidget(label)
            inputs.body.addWidget(field)
        inputs.body.addStretch()
        self._hint(inputs, "aero.units")
        actions = QHBoxLayout()
        self.clear = secondary_button(ctx.t("aero.clear"), self.clear_inputs)
        self.example = primary_button(ctx.t("aero.example"), self.load_example)
        actions.addWidget(self.clear)
        actions.addWidget(self.example, 1)
        inputs.body.addLayout(actions)

        results = QVBoxLayout()
        results.setSpacing(14)
        split.addLayout(results, 2)
        forces = Card(ctx.t("aero.point"))
        results.addWidget(forces)
        self._metrics(forces, ("lift", "drag", "ratio"), large=True)
        self._hint(forces, "aero.formulas")
        self.status = plain_label()
        self.status.setWordWrap(True)
        forces.body.addWidget(self.status)
        flow = Card(ctx.t("aero.flow"))
        self._metrics(flow, ("dynamic", "mach", "reynolds"))
        self._hint(flow, "aero.flowFormulas")
        results.addWidget(flow)
        atmosphere = Card(ctx.t("aero.isa"))
        self._metrics(
            atmosphere, ("temperature", "pressure", "density", "sound", "viscosity", "height")
        )
        self._hint(atmosphere, "aero.layers")
        results.addWidget(atmosphere)
        layout.addStretch()
        ctx.events.task_finished.connect(self.finished)
        self.invalidate()

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("aero.title"), self.ctx.t("aero.subtitle")

    def _hint(self, card: Card, key: str) -> None:
        label = plain_label(self.ctx.t(key))
        label.setObjectName("Secondary")
        label.setWordWrap(True)
        card.body.addWidget(label)

    def _metrics(self, card: Card, keys: tuple[str, ...], *, large: bool = False) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        for index, key in enumerate(keys):
            row, col = divmod(index, 3)
            label = plain_label(self.ctx.t("aero." + key))
            label.setObjectName("Secondary")
            value = plain_label()
            value.setAccessibleName(label.text())
            value.setObjectName("KpiValue" if large else "EmptyTitle")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(label, row * 2, col)
            grid.addWidget(value, row * 2 + 1, col)
            grid.setColumnStretch(col, 1)
            self.values[key] = value
        card.body.addLayout(grid, 1)

    def clear_inputs(self) -> None:
        for field in self.fields.values():
            field.clear()
        self.fields["altitude"].setFocus()

    def load_example(self) -> None:
        for key, text in _EXAMPLE.items():
            self.fields[key].setText(self._localize(text))
        self.compute()

    def invalidate(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        for label in self.values.values():
            label.setText("—")
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("aero.start"))
        self.clear.setEnabled(any(field.text() for field in self.fields.values()))
        if self.fields["altitude"].text().strip():
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        fields = {key: field.text().strip() for key, field in self.fields.items()}
        if not fields["altitude"] or self.task:
            return

        def run(task: TaskContext) -> Atmosphere | Reading:
            task.check_cancelled()
            return _calculate(fields)

        self.status.setText(self.ctx.t("aero.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("aero.title"), run)

    def finished(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        result = job.result()
        set_tone(self.status, "secondary")
        if isinstance(result, Atmosphere):
            self._show_air(result)
            self.status.setText(self.ctx.t("aero.complete"))
            return
        self._show_air(result.point.air)
        self._show("dynamic", result.point.dynamic_pressure_pa, "Pa", 1)
        self._show("mach", result.point.mach, "", 3)
        if result.reynolds is not None:
            self._show("reynolds", result.reynolds, "", 0)
        forces = result.forces
        if forces is None:
            self.status.setText(self.ctx.t("aero.needWing"))
            return
        for key, force in (("lift", forces.lift_n), ("drag", forces.drag_n)):
            if abs(force) >= 1000:
                self._show(key, force / 1000, "kN", 2)
            else:
                self._show(key, force, "N", 2)
        if forces.lift_to_drag is None:
            self.values["ratio"].setText(self.ctx.t("aero.undefined"))
            self.status.setText(self.ctx.t("aero.zeroDrag"))
        else:
            self._show("ratio", forces.lift_to_drag, "", 1)
            self.status.setText(self.ctx.t("aero.assumptions"))

    def _show_air(self, air: Atmosphere) -> None:
        self._show("height", air.altitude_m, "m", 1)
        self._show("temperature", air.temperature_k, "K", 2)
        self._show("pressure", air.pressure_pa, "Pa", 1)
        self._show("density", air.density_kg_m3, "kg/m³", 4)
        self._show("sound", air.speed_of_sound_m_s, "m/s", 2)
        self._show("viscosity", air.dynamic_viscosity_pa_s, "Pa·s", 4)

    def _localize(self, text: str) -> str:
        if self.ctx.services.translator.language == "fr":
            return text.replace(",", "\u202f").replace(".", ",")
        return text

    def _show(self, key: str, value: float, unit: str, decimals: int) -> None:
        if value and (abs(value) < 10**-decimals or abs(value) >= 1e8):
            mantissa, exponent = f"{value:.4e}".split("e")
            text = f"{mantissa} \u00d7 10{str(int(exponent)).translate(_SUPERSCRIPT)}"
        else:
            text = f"{value or 0:,.{decimals}f}"
        self.values[key].setText(f"{self._localize(text)} {unit}".rstrip())
