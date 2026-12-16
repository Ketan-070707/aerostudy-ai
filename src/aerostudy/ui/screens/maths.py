"""Text input and exact rational calculations for the first mathematics lab."""

import logging

from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mathematics.expressions import ExpressionError, exact, parse
from aerostudy.ui.components import Card, primary_button, secondary_button
from aerostudy.ui.context import UiContext
from aerostudy.ui.science import ExpressionInput

_log = logging.getLogger(__name__)


class MathInput(ExpressionInput):
    def refresh(self) -> None:
        text = self.field.text()
        try:
            latex = parse(text).latex() if text.strip() else ""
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
        self.task: TaskHandle[str] | None = None
        t = ctx.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)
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
        actions = QHBoxLayout()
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
        examples = Card(t("math.examples"))
        column.addWidget(examples)
        row = QHBoxLayout()
        for example in ("1/2 + 1/3", "2(x + 1)", "x² sin(x)", "sqrt(1 + x^2)", "2x + 3 = 7"):
            button = secondary_button(example)
            button.clicked.connect(lambda _checked=False, value=example: field.setText(value))
            row.addWidget(button)
        row.addStretch()
        examples.body.addLayout(row)
        for key in ("math.syntaxHelp", "math.scope", "math.bounds"):
            hint = QLabel(t(key))
            hint.setObjectName("Secondary")
            hint.setWordWrap(True)
            examples.body.addWidget(hint)
        column.addStretch()
        field.textChanged.connect(self.invalidate)
        field.returnPressed.connect(self.compute)
        ctx.events.task_finished.connect(self.finished)
        self.invalidate()

    def header_texts(self) -> tuple[str, str]:
        return self.ctx.t("screen.maths"), self.ctx.t("math.subtitle")

    def invalidate(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None
        self.result.clear()
        self.result.hide()
        self.editor.show_latex("")
        try:
            expression = parse(self.editor.field.text())
        except ExpressionError:
            self.calculate.setEnabled(False)
            self.copy.setEnabled(False)
        else:
            self.calculate.setEnabled(expression.numeric)
            self.copy.setEnabled(True)

    def copy_latex(self) -> None:
        QApplication.clipboard().setText(parse(self.editor.field.text()).latex())

    def compute(self) -> None:
        if not self.calculate.isEnabled():
            return
        expr = parse(self.editor.field.text())

        def run(task: TaskContext) -> str:
            task.check_cancelled()
            return exact(expr)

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
            self.result.setText(self.ctx.t("math.result", value=handle.result()))
        else:
            self.result.setText(self.ctx.t(event.message_key or "error.generic"))
