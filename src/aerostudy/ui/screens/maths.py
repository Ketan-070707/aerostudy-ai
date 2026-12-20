"""Arithmetic, equation and matrix tools for the mathematics lab."""

import logging
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mathematics.algebra import MatrixReport, Solution, Step, problem, solve
from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.plotting import Samples, sample
from aerostudy.ui.components import Card, primary_button, secondary_button, text_field
from aerostudy.ui.context import UiContext
from aerostudy.ui.science import ExpressionInput, SciencePlot
from aerostudy.ui.screens.calculus import ADVANCED, CalculusPage
from aerostudy.ui.theme import Tokens

_log = logging.getLogger(__name__)


class MathInput(ExpressionInput):
    def refresh(self) -> None:
        text = self.field.text()
        try:
            latex = problem(text).latex() if text.strip() else ""
        except ExpressionError as error:
            _log.debug("Expression preview: %s", error.detail)
            self.show_latex("")
            self.fallback.setText(self.translate(error.message_key))
        else:
            self.show_latex(latex)


class MathsScreen(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Solution | MatrixReport | str] | None = None
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.tabs.addTab(scroll, t("calc.algebra"))
        self.calculus = CalculusPage(ctx)
        self.tabs.addTab(self.calculus, t("calc.tab"))
        self.tools = {group: CalculusPage(ctx, group) for group in ADVANCED}
        for group, page in self.tools.items():
            self.tabs.addTab(page, t("tools." + group))
        body = QWidget()
        scroll.setWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(24, 18, 24, 24)
        column.setSpacing(16)
        card = Card(t("math.input"))
        column.addWidget(card)
        self.editor = MathInput(ctx.theme, t)
        field = self.editor.field
        field.setPlaceholderText(t("math.placeholder"))
        field.setAccessibleName(t("math.input"))
        card.body.addWidget(self.editor)
        symbols = QHBoxLayout()
        for symbol in (
            "x",
            "π",
            "²",
            "^",
            "\u00d7",
            "÷",
            "=",
            "()",
            "√",
            "sin",
            "cos",
            "tan",
            "ln",
            "exp",
        ):
            button = secondary_button(symbol, partial(self.insert_symbol, symbol))
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            symbols.addWidget(button)
        self.editor.body.insertLayout(1, symbols)
        actions = QHBoxLayout()
        self.graph = FunctionGraph(ctx, self.editor)
        column.addWidget(self.graph)
        self.trace = secondary_button(t("plot.trace"), self.open_graph)
        actions.addWidget(self.trace)
        self.calculate = primary_button(t("math.calculate"), self.compute)
        self.copy = secondary_button(t("math.copy"), self.copy_latex)
        actions.addStretch()
        actions.addWidget(self.copy)
        actions.addWidget(self.calculate)
        card.body.addLayout(actions)
        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.setObjectName("EmptyTitle")
        card.body.addWidget(self.result)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.steps = Reduction(ctx)
        column.addWidget(self.steps)
        examples = Card(t("math.examples"))
        column.addWidget(examples)
        row = QHBoxLayout()
        for example in ("sin(x)", "1/2 + 1/3", "2(x + 1)", "x² = 2", "x+y=3; x-y=1", "[2 1; 1 2]"):
            button = secondary_button(example, partial(field.setText, example))
            row.addWidget(button)
        row.addStretch()
        examples.body.addLayout(row)
        for key in ("math.scope", "math.matrixHelp", "math.syntaxHelp", "math.bounds"):
            hint = QLabel(t(key))
            hint.setObjectName("Secondary")
            hint.setWordWrap(True)
            examples.body.addWidget(hint)
        column.addStretch()
        field.textChanged.connect(lambda: self.editor.show_latex(""))
        field.textChanged.connect(self.invalidate)
        field.returnPressed.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        self.invalidate()

    def insert_symbol(self, symbol: str) -> None:
        field = self.editor.field
        field.setFocus()
        selected = field.selectedText()
        if symbol in ("√", "()", "sin", "cos", "tan", "ln", "exp"):
            name = {"√": "sqrt", "()": ""}.get(symbol, symbol)
            field.insert(f"{name}({selected})")
            if not selected:
                field.cursorBackward(False)
        elif symbol == "²" and selected:
            field.insert(f"({selected})²")
        else:
            field.insert(symbol)

    def open_graph(self) -> None:
        self.invalidate()
        self.graph.show()
        self.graph.draw()

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("screen.maths"), self.ctx.t("math.subtitle")

    def invalidate(self) -> None:
        self.trace.setEnabled(bool(self.editor.field.text().strip()))
        self.graph.reset()
        self.graph.hide()
        if self.task:
            self.task.cancel()
            self.task = None
        self.steps.hide()
        self.result.clear()
        self.result.hide()
        try:
            expression = problem(self.editor.field.text())
        except ExpressionError:
            self.calculate.setEnabled(False)
            self.copy.setEnabled(False)
        else:
            self.calculate.setEnabled(expression.calculable)
            self.copy.setEnabled(True)

    def copy_latex(self) -> None:
        QApplication.clipboard().setText(problem(self.editor.field.text()).latex())

    def compute(self) -> None:
        if not self.calculate.isEnabled():
            return
        self.invalidate()
        expr = problem(self.editor.field.text())

        def run(task: TaskContext) -> Solution | MatrixReport | str:
            task.check_cancelled()
            return solve(expr)

        self.calculate.setEnabled(False)
        self.result.setText(self.ctx.t("math.busy"))
        self.result.show()
        self.task = self.ctx.services.tasks.submit(self.ctx.t("math.calculate"), run)

    def finished(self, event: TaskFinished) -> None:
        if not self.task or self.task.task_id != event.task_id:
            return
        handle = self.task
        self.task = None
        self.calculate.setEnabled(True)
        if event.state is TaskState.SUCCEEDED:
            self.show_answer(handle.result())
        else:
            self.result.setText(self.ctx.t(event.message_key or "error.generic"))

    def show_answer(self, answer: Solution | MatrixReport | str) -> None:
        t = self.ctx.t
        if isinstance(answer, str):
            self.result.setText(t("math.result", value=answer))
            return
        lines: list[str] = []
        if isinstance(answer, Solution):
            title = {
                "none": "math.none",
                "unique": "math.unique",
                "infinite": "math.infinite",
                "roots": "math.roots",
            }[answer.kind]
            lines.append(t(title))
            if answer.values:
                lines.append("    ·    ".join(answer.values))
            if answer.free:
                lines.append(t("math.free", names=", ".join(answer.free)))
            headers = [*answer.variables, "b"]
        else:
            lines.append(t("math.rank", rank=answer.rank))
            width = len(answer.steps[0].rows[0])
            headers = [f"C{i + 1}" for i in range(width)]
            if answer.determinant is None:
                lines.append(t("math.rectangular"))
            else:
                n = width // 2
                headers = [f"A{i + 1}" for i in range(n)] + [f"I{i + 1}" for i in range(n)]
                lines[0] += f"    ·    det(A) = {answer.determinant}"
                if answer.inverse:
                    rows = ["   ".join(map(str, row)) for row in answer.inverse]
                    lines.append("A⁻¹ = [ " + " ; ".join(rows) + " ]")
                else:
                    lines.append(t("math.singular"))
                lines.append(t("math.approx" if answer.approximate else "math.eigen"))
                for pair in answer.spectrum:
                    lines.append(f"λ = {pair.value}     v = ({', '.join(pair.vector)})")
        self.result.setText("\n".join(lines))
        if answer.steps:
            self.steps.load(answer.steps, headers)


class Reduction(Card):
    """Browse immutable snapshots without rerunning the solver."""

    def __init__(self, ctx: UiContext) -> None:
        super().__init__(ctx.t("math.steps"))
        self.ctx = ctx
        self.snapshots: tuple[Step, ...] = ()
        self.index = 0
        tools = QHBoxLayout()
        self.operation = QLabel()
        self.operation.setWordWrap(True)
        tools.addWidget(self.operation, 1)
        self.previous = secondary_button(ctx.t("math.previous"), lambda: self.change_step(-1))
        self.next = secondary_button(ctx.t("math.next"), lambda: self.change_step(1))
        tools.addWidget(self.previous)
        tools.addWidget(self.next)
        self.body.addLayout(tools)
        self.table = QTableWidget()
        self.table.setAccessibleName(ctx.t("math.steps"))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.body.addWidget(self.table)
        self.style_table(ctx.theme.tokens)
        ctx.theme.changed.connect(self.style_table)

    def style_table(self, tokens: Tokens) -> None:
        self.table.setStyleSheet(
            f"QTableWidget {{color:{tokens.text_primary}; background:{tokens.bg_card};"
            f"alternate-background-color:{tokens.bg_elevated}; gridline-color:{tokens.border};"
            f"border: 1px solid {tokens.border};}}"
            f"QHeaderView::section {{background:{tokens.bg_elevated};color:{tokens.text_secondary};"
            "border:none; padding:5px;}"
            f"QTableCornerButton::section {{background:{tokens.bg_elevated}; border:none;}}"
            f"QHeaderView {{background:{tokens.bg_elevated};}}"
        )

    def load(self, snapshots: tuple[Step, ...], headers: list[str]) -> None:
        self.snapshots = snapshots
        self.index = 0
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        n = len(snapshots[0].rows)
        self.table.setRowCount(n)
        self.table.setVerticalHeaderLabels([f"L{i + 1}" for i in range(n)])
        self.table.setFixedHeight(56 + n * self.table.verticalHeader().defaultSectionSize())
        self.change_step(0)
        self.show()

    def change_step(self, offset: int) -> None:
        self.index += offset
        step = self.snapshots[self.index]
        self.operation.setText(
            self.ctx.t(
                "math.step",
                current=self.index + 1,
                total=len(self.snapshots),
                operation=step.operation or self.ctx.t("math.initial"),
            )
        )
        self.previous.setEnabled(self.index > 0)
        self.next.setEnabled(self.index + 1 < len(self.snapshots))
        widest = 72
        for i, row in enumerate(step.rows):
            for j, number in enumerate(row):
                text = str(number)
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, j, item)
                widest = max(widest, self.table.fontMetrics().horizontalAdvance(text) + 20)
        self.table.horizontalHeader().setMinimumSectionSize(widest)


class FunctionGraph(Card):
    def __init__(self, ctx: UiContext, editor: MathInput) -> None:
        super().__init__(ctx.t("plot.title"))
        self.ctx = ctx
        self.editor = editor
        self.job: TaskHandle[Samples] | None = None
        self.chart: SciencePlot | None = None
        controls = QHBoxLayout()
        self.x_min = text_field("", "-10")
        self.x_max = text_field("", "10")
        for field, key in ((self.x_min, "plot.min"), (self.x_max, "plot.max")):
            field.setAccessibleName(ctx.t(key))
            field.setMaximumWidth(110)
            controls.addWidget(QLabel(ctx.t(key)))
            controls.addWidget(field)
            field.textChanged.connect(self.reset)
            field.returnPressed.connect(self.draw)
        controls.addWidget(secondary_button(ctx.t("plot.update"), self.draw))
        controls.addStretch()
        self.exports = [secondary_button(ext, partial(self.export, ext)) for ext in ("PNG", "CSV")]
        for button in self.exports:
            controls.addWidget(button)
        self.body.addLayout(controls)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.body.addWidget(self.status)
        ctx.events.task_finished.connect(self.finished)

    def reset(self) -> None:
        if self.job:
            self.job.cancel()
            self.job = None
        if self.chart:
            self.chart.hide()
        self.status.clear()
        for button in self.exports:
            button.setEnabled(False)

    def draw(self) -> None:
        self.reset()
        source, a, b = self.editor.field.text(), self.x_min.text(), self.x_max.text()

        def run(task: TaskContext) -> Samples:
            task.check_cancelled()
            return sample(source, a, b)

        self.status.setText(self.ctx.t("math.busy"))
        self.job = self.ctx.services.tasks.submit(self.ctx.t("plot.trace"), run)

    def finished(self, event: TaskFinished) -> None:
        if not self.job or self.job.task_id != event.task_id:
            return
        job, self.job = self.job, None
        if event.state is not TaskState.SUCCEEDED:
            self.status.setText(self.ctx.t(event.message_key or "error.generic"))
            return
        data = job.result()
        if self.chart is None:
            self.chart = SciencePlot(self.ctx.theme, "x", "f(x)")
            self.chart.setMinimumHeight(240)
            self.body.addWidget(self.chart)
        self.chart.show()
        self.chart.set_series(data.x, data.y, data.breaks)
        self.status.setText(self.ctx.t("plot.help"))
        for button in self.exports:
            button.setEnabled(True)

    def export(self, ext: str) -> None:
        name, _ = QFileDialog.getSaveFileName(
            self, self.ctx.t("plot.title"), "f." + ext.lower(), f"{ext} (*.{ext.lower()})"
        )
        if name and self.chart:
            try:
                if ext == "PNG":
                    self.chart.export_png(Path(name))
                else:
                    self.chart.export_csv(Path(name))
            except OSError:
                _log.exception("Graph export failed")
                self.status.setText(self.ctx.t("science.export"))
