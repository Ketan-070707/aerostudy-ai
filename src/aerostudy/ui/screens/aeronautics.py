"""Editable ISA and aerodynamic point, calculated off the UI thread in SI."""

from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from aerostudy.aeronautics.flight import (
    Atmosphere,
    FlightPoint,
    Forces,
    flight_point,
    isa,
)
from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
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
from aerostudy.ui.screens.flight_charts import PRESETS, FlightChart
from aerostudy.ui.screens.flight_forms import (
    EXAMPLE,
    INPUTS,
    OUTPUTS,
    Performance,
    evaluate,
    quantity,
)

_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


@dataclass(frozen=True)
class Reading:
    point: FlightPoint
    reynolds: float | None
    forces: Forces | None


def _calculate(fields: dict[str, str]) -> Atmosphere | Reading:
    altitude = quantity(fields["altitude"], "m", "aero.invalidAltitude")
    if not fields["speed"]:
        return isa(altitude)
    point = flight_point(
        altitude_m=altitude,
        speed_m_s=quantity(fields["speed"], "m/s", "aero.invalidSpeed"),
    )
    reynolds = None
    if fields["chord"]:
        reynolds = point.reynolds(quantity(fields["chord"], "m", "aero.invalidChord"))
    forces = None
    if fields["area"] and fields["cl"] and fields["cd"]:
        forces = point.forces(
            area_m2=quantity(fields["area"], "m²", "aero.invalidArea"),
            cl=quantity(fields["cl"], "", "aero.invalidCoefficient"),
            cd=quantity(fields["cd"], "", "aero.invalidCoefficient"),
        )
    return Reading(point, reynolds, forces)


class AeronauticsScreen(QScrollArea):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Atmosphere | Reading | Performance] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(240)
        self.timer.timeout.connect(self.compute)
        self.fields: dict[str, QLineEdit] = {}
        self.values: dict[str, QLabel] = {}
        self.outputs: dict[str, dict[str, QLabel]] = {}
        self.statuses: dict[str, QLabel] = {}
        self.mode = "point"
        self.active: tuple[str, ...] = ()
        self.setWidgetResizable(True)
        page = QWidget()
        self.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(14)
        warning = StatusBadge()
        warning.setText(ctx.t("aero.warning"))
        set_tone(warning, "warning")
        library = QHBoxLayout()
        library.addWidget(warning)
        library.addStretch()
        self.aircraft = QComboBox()
        self.aircraft.setAccessibleName(ctx.t("aero.library"))
        for name, (_, url) in PRESETS.items():
            self.aircraft.addItem(name if url else ctx.t("aero.fiction", name=name), name)
        library.addWidget(self.aircraft)
        self.load = secondary_button(ctx.t("aero.loadAircraft"), self.load_aircraft)
        library.addWidget(self.load)
        layout.addLayout(library)
        self.charts: dict[str, FlightChart] = {}
        self.chart_rows: dict[str, QHBoxLayout] = {}
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        for key in INPUTS:
            self.tabs.addTab(ctx.t("aero.tab." + key))
        layout.addWidget(self.tabs)

        split = QHBoxLayout()
        split.setSpacing(16)
        layout.addLayout(split)
        inputs = Card(ctx.t("aero.inputs"))
        split.addWidget(inputs, 1)
        self.form = QFormLayout()
        self.form.setSpacing(9)
        self.method = QComboBox()
        self.method.setAccessibleName(ctx.t("aero.method"))
        self.method.addItems([ctx.t("aero.direct"), ctx.t("aero.geometry")])
        for key in EXAMPLE:
            if key == "k":
                self.form.addRow(ctx.t("aero.method"), self.method)
            label = plain_label(ctx.t("aero." + key))
            label.setObjectName("Secondary")
            field = text_field()
            label.setBuddy(field)
            field.setAccessibleName(label.text())
            field.textChanged.connect(self.invalidate)
            field.returnPressed.connect(self.compute)
            self.fields[key] = field
            self.form.addRow(label, field)
        inputs.body.addLayout(self.form)

        self.units = plain_label()
        self.units.setObjectName("Secondary")
        self.units.setWordWrap(True)
        inputs.body.addWidget(self.units)
        actions = QHBoxLayout()
        self.clear = secondary_button(ctx.t("aero.clear"), self.clear_inputs)
        self.example = primary_button(ctx.t("aero.example"), self.load_example)
        actions.addWidget(self.clear)
        actions.addWidget(self.example, 1)
        inputs.body.addLayout(actions)
        inputs.body.addStretch()

        self.stack = QStackedWidget()
        split.addWidget(self.stack, 2)
        results = self._new_panel("point")
        forces = Card(ctx.t("aero.point"))
        results.addWidget(forces)
        self._metrics(forces, ("lift", "drag", "ratio"), large=True)
        self._hint(forces, "aero.formulas")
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
        for mode, keys in OUTPUTS.items():
            panel = self._new_panel(mode)
            summary = Card(ctx.t("aero.tab." + mode))
            self._metrics(summary, keys[:3], large=True)
            summary.body.addWidget(self.status)
            panel.addWidget(summary)
            details = Card(ctx.t("aero.details"))
            self._metrics(details, keys[3:])
            panel.addWidget(details)
            if mode in ("polar", "level"):
                self.chart_rows[mode] = QHBoxLayout()
                panel.addLayout(self.chart_rows[mode])
            model = Card(ctx.t("aero.model"))
            self._hint(model, "aero.formula." + mode)
            self._hint(model, "aero.limits." + mode)
            panel.addWidget(model)
        layout.addStretch()
        ctx.events.task_finished.connect(self.finished)
        self.tabs.currentChanged.connect(self.change_mode)
        self.method.currentIndexChanged.connect(self.change_mode)
        self.change_mode()

    def _new_panel(self, mode: str) -> QVBoxLayout:
        page = QWidget()
        self.stack.addWidget(page)
        self.values = {}
        self.outputs[mode] = self.values
        self.status = plain_label()
        self.status.setWordWrap(True)
        self.statuses[mode] = self.status
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        return layout

    def change_mode(self) -> None:
        index = self.tabs.currentIndex()
        self.mode = tuple(INPUTS)[index]
        self.stack.setCurrentIndex(index)
        self.values = self.outputs[self.mode]
        self.status = self.statuses[self.mode]
        self.active = INPUTS[self.mode]
        has_polar = "cd0" in self.active
        self.form.setRowVisible(self.method, has_polar)
        if has_polar:
            self.active += ("k",) if self.method.currentIndex() == 0 else ("efficiency", "aspect")
        wrap = QFormLayout.RowWrapPolicy
        self.form.setRowWrapPolicy(wrap.WrapAllRows if self.mode == "point" else wrap.DontWrapRows)
        for key, field in self.fields.items():
            self.form.setRowVisible(field, key in self.active)
        self.units.setText(self.ctx.t("aero.units" if self.mode == "point" else "aero.inputHint"))
        self.invalidate()
        self.verticalScrollBar().setValue(0)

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

    def load_aircraft(self) -> None:
        name = str(self.aircraft.currentData())
        values, url = PRESETS[name]
        text = (
            self.ctx.t(
                "aero.source", mass=values["mass"], area=self._localize(values["area"]), url=url
            )
            if url
            else self.ctx.t("aero.training")
        )
        if (
            QMessageBox.question(self, name, text + "\n\n" + self.ctx.t("aero.replace"))
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.method.setCurrentIndex(0)
        for key, field in self.fields.items():
            field.setText(self._localize(values.get(key, "")))
        self.tabs.setCurrentIndex(2)
        self.invalidate()
        self.compute()

    def clear_inputs(self) -> None:
        for key in self.active:
            self.fields[key].clear()
        self.fields[self.active[0]].setFocus()

    def load_example(self) -> None:
        for key in self.active:
            self.fields[key].setText(self._localize(EXAMPLE[key]))
        self.compute()

    def invalidate(self) -> None:
        self.timer.stop()
        for chart in self.charts.values():
            chart.hide()
        if self.task:
            self.task.cancel()
            self.task = None
        for label in self.values.values():
            label.setText("—")
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("aero.start" if self.mode == "point" else "aero.fill"))
        self.clear.setEnabled(any(self.fields[key].text() for key in self.active))
        if self.ready():
            self.timer.start()

    def ready(self) -> bool:
        required = ("altitude",) if self.mode == "point" else self.active
        return all(self.fields[key].text().strip() for key in required)

    def compute(self) -> None:
        self.timer.stop()
        mode = self.mode
        fields = {key: self.fields[key].text().strip() for key in self.active}
        if not self.ready() or self.task:
            return

        def run(task: TaskContext) -> Atmosphere | Reading | Performance:
            task.check_cancelled()
            return _calculate(fields) if mode == "point" else evaluate(mode, fields)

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
        if isinstance(result, Performance):
            for curve in result.curves:
                if curve.name not in self.charts:
                    chart = FlightChart(self.ctx, curve.name)
                    self.charts[curve.name] = chart
                    self.chart_rows[self.mode].addWidget(chart, 1)
                self.charts[curve.name].display(curve)
            for key, metric in result.values.items():
                if isinstance(metric, str):
                    self.values[key].setText(self.ctx.t(metric))
                else:
                    self._show(key, *metric)
            self.status.setText(self.ctx.t(result.note))
            if result.note in {"aero.unstable", "aero.limited"}:
                set_tone(self.status, "warning")
            return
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
        if text.startswith("-"):
            text = "\u2212" + text[1:]
        self.values[key].setText(f"{self._localize(text)} {unit}".rstrip())
