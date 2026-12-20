"""Torsor and rigid body equilibrium lab."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.ui.components import (
    Card,
    plain_label,
    primary_button,
    secondary_button,
    set_tone,
    text_field,
)
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.beam import BeamPanel
from aerostudy.ui.screens.statics_forms import EXAMPLES, MODES, Row, calculate
from aerostudy.ui.screens.strength import StrengthPanel


class MechanicsScreen(QScrollArea):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.mode = ""
        self.history: dict[str, tuple[str, list[Row]]] = {}
        self.rows: list[tuple[QLineEdit, QLineEdit, QLineEdit]] = []
        self.task: TaskHandle[tuple[str, str]] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(220)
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
        for key in MODES:
            self.tabs.addTab(ctx.t("mech." + key))
        self.tabs.addTab(ctx.t("beam.title"))
        self.tabs.addTab(ctx.t("strength.title"))
        layout.addWidget(self.tabs)
        self.strength = StrengthPanel(ctx)
        layout.addWidget(self.strength)
        self.beam = BeamPanel(ctx)
        layout.addWidget(self.beam)
        self.torsors = QWidget()
        layout.addWidget(self.torsors)
        layout.addStretch()
        layout = QVBoxLayout(self.torsors)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        split = QHBoxLayout()
        split.setSpacing(16)
        layout.addLayout(split)
        inputs = Card(ctx.t("mech.inputs"))
        split.addWidget(inputs, 3)
        self.hint = plain_label()
        self.hint.setWordWrap(True)
        self.hint.setObjectName("Secondary")
        inputs.body.addWidget(self.hint)
        self.grid = QGridLayout()
        self.grid.setSpacing(8)
        inputs.body.addLayout(self.grid)
        self.controls = QWidget()
        buttons = QHBoxLayout(self.controls)
        buttons.setContentsMargins(0, 0, 0, 0)
        self.add = secondary_button(ctx.t("mech.add"), self.add_row)
        self.remove = secondary_button(ctx.t("mech.remove"), self.remove_row)
        buttons.addWidget(self.add)
        buttons.addWidget(self.remove)
        inputs.body.addWidget(self.controls)
        self.target_box = QWidget()
        target_layout = QHBoxLayout(self.target_box)
        target_layout.setContentsMargins(0, 0, 0, 0)
        target_layout.addWidget(plain_label(ctx.t("mech.target")))
        self.target = text_field(ctx.t("mech.xyz"))
        self.target.setAccessibleName(ctx.t("mech.target"))
        self.target.textChanged.connect(self.invalidate)
        target_layout.addWidget(self.target)
        inputs.body.addWidget(self.target_box)
        actions = QHBoxLayout()
        self.clear = secondary_button(ctx.t("mech.clear"), self.reset)
        self.example = primary_button(ctx.t("mech.example"), self.load_example)
        actions.addWidget(self.clear)
        actions.addWidget(self.example, 1)
        inputs.body.addLayout(actions)
        inputs.body.addStretch()

        output = Card(ctx.t("mech.results"))
        split.addWidget(output, 2)
        self.status = plain_label()
        self.status.setWordWrap(True)
        output.body.addWidget(self.status)
        self.result = plain_label()
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.result.setObjectName("EmptyTitle")
        output.body.addWidget(self.result)
        output.body.addStretch()
        model = Card(ctx.t("mech.model"))
        self.formula = plain_label()
        self.formula.setWordWrap(True)
        model.body.addWidget(self.formula)
        layout.addWidget(model)
        layout.addStretch()
        self.tabs.currentChanged.connect(self.change_mode)
        self.change_mode()

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("mech.title"), self.ctx.t("mech.subtitle")

    def snapshot(self) -> list[Row]:
        return [(p.text(), r.text(), m.text()) for p, r, m in self.rows]

    def change_mode(self) -> None:
        is_beam = self.tabs.currentIndex() == len(MODES)
        is_strength = self.tabs.currentIndex() == len(MODES) + 1
        self.strength.setVisible(is_strength)
        self.torsors.setVisible(not is_beam and not is_strength)
        self.beam.setVisible(is_beam)
        self.verticalScrollBar().setValue(0)
        if is_beam or is_strength:
            return
        if self.mode:
            self.history[self.mode] = (self.target.text(), self.snapshot())
        self.mode = MODES[self.tabs.currentIndex()]
        pfs = self.mode == "pfs"
        self.controls.setVisible(pfs)
        self.target_box.setVisible(not pfs)
        self.hint.setText(self.ctx.t("mech.hint") + " " + self.ctx.t("mech.help." + self.mode))
        self.formula.setText(
            self.ctx.t("mech.formula." + self.mode) + "\n" + self.ctx.t("mech.bounds")
        )
        if self.mode in self.history:
            self.populate(*self.history[self.mode])
        else:
            self.reset()
        self.verticalScrollBar().setValue(0)

    def reset(self) -> None:
        self.populate("", [("", "", "")] * 2)

    def load_example(self) -> None:
        self.populate(*EXAMPLES[self.mode])
        self.compute()

    def add_row(self) -> None:
        self.populate("", [*self.snapshot(), ("", "", "")])
        self.rows[-1][0].setFocus()

    def remove_row(self) -> None:
        self.populate("", self.snapshot()[:-1])

    def populate(self, target: str, data: list[Row]) -> None:
        while (item := self.grid.takeAt(0)) is not None:
            widget = item.widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        self.rows.clear()
        self.target.setText(target)
        mixed = self.mode == "power"
        labels = (
            ("point", "omega", "speed") if self.mode == "velocity" else ("point", "force", "moment")
        )
        if mixed:
            labels = ("point", "mixedR", "mixedM")
        for col, key in enumerate(labels, 1):
            self.grid.addWidget(plain_label(self.ctx.t("mech." + key)), 0, col)
            self.grid.setColumnStretch(col, 1)
        for i, row in enumerate(data, 1):
            self.grid.addWidget(plain_label(str(i)), i, 0)
            fields = (text_field(), text_field(), text_field())
            for j, (field, value) in enumerate(zip(fields, row, strict=True), 1):
                field.setPlaceholderText(self.ctx.t("mech.xyz"))
                field.setAccessibleName(f"{i} " + self.ctx.t("mech." + labels[j - 1]))
                field.setText(value)
                field.textChanged.connect(self.invalidate)
                self.grid.addWidget(field, i, j)
            self.rows.append(fields)
        self.add.setEnabled(len(data) < 24)
        self.remove.setEnabled(len(data) > 1)
        self.invalidate()

    def ready(self) -> bool:
        return (self.mode == "pfs" or bool(self.target.text().strip())) and all(
            field.text().strip() for row in self.rows for field in row
        )

    def invalidate(self) -> None:
        self.timer.stop()
        if self.task:
            self.task.cancel()
            self.task = None
        self.result.clear()
        set_tone(self.status, "secondary")
        self.status.setText(self.ctx.t("mech.start"))
        if self.ready():
            self.timer.start()

    def compute(self) -> None:
        self.timer.stop()
        if self.task or not self.ready():
            return
        mode, rows, target = self.mode, self.snapshot(), self.target.text()
        french = self.ctx.services.translator.language == "fr"

        def run(task: TaskContext) -> tuple[str, str]:
            task.check_cancelled()
            return calculate(mode, rows, target, french)

        self.status.setText(self.ctx.t("mech.busy"))
        self.task = self.ctx.services.tasks.submit(self.ctx.t("mech.title"), run)

    def finished(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        if event.state != TaskState.SUCCEEDED:
            set_tone(self.status, "danger")
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        state, result = job.result()
        self.status.setText(self.ctx.t("mech." + state))
        set_tone(self.status, "warning" if state == "unbalanced" else "success")
        self.result.setText(result)
