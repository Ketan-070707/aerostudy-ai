"""Check one immutable arithmetic claim from a completed answer, entirely locally."""

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from aerostudy.core.tasks import TaskContext, TaskFinished, TaskHandle, TaskState
from aerostudy.mathematics.verification import Check, recompute
from aerostudy.ui.components import StatusBadge, plain_label, plain_tip, secondary_button, set_tone
from aerostudy.ui.context import UiContext


class Verifier(QWidget):
    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.task: TaskHandle[Check] | None = None
        self.claims: list[str] = []
        ctx.events.task_finished.connect(self.finished)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.combo.setMinimumContentsLength(6)
        self.combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.combo.setAccessibleName(ctx.t("verify.claim"))
        self.combo.currentIndexChanged.connect(self.clear)
        bar.addWidget(self.combo, 1)
        self.button = secondary_button(ctx.t("verify.action"), self.run)
        self.button.setToolTip(ctx.t("verify.scope"))
        bar.addWidget(self.button)
        self.badge = StatusBadge()
        self.badge.setText(ctx.t("verify.match"))
        self.badge.setToolTip(ctx.t("verify.scope"))
        set_tone(self.badge, "success")
        self.badge.hide()
        bar.addWidget(self.badge)
        self.outcome = plain_label()
        self.outcome.setWordWrap(True)
        self.outcome.hide()
        layout.addWidget(self.outcome)

    def load(self, claims: list[str]) -> None:
        self.clear()
        self.claims = claims
        self.combo.clear()
        self.combo.addItems(claims)
        self.show()

    def clear(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None
        self.button.setEnabled(True)
        self.outcome.clear()
        self.outcome.hide()
        self.badge.hide()
        self.combo.setToolTip(plain_tip(self.combo.currentText()))

    def run(self) -> None:
        index = self.combo.currentIndex()
        if self.task or not 0 <= index < len(self.claims):
            return
        text = self.claims[index]

        def work(task: TaskContext) -> Check:
            task.check_cancelled()
            return recompute(text)

        self.clear()
        self.button.setEnabled(False)
        self.say("verify.busy", "secondary")
        self.task = self.ctx.services.tasks.submit(self.ctx.t("verify.action"), work)

    def say(self, key: str, tone: str, **params: str) -> None:
        set_tone(self.outcome, tone)
        self.outcome.setText(self.ctx.t(key, **params))
        self.outcome.show()

    def finished(self, event: TaskFinished) -> None:
        if self.task is None or self.task.task_id != event.task_id:
            return
        job, self.task = self.task, None
        self.button.setEnabled(True)
        if event.state != TaskState.SUCCEEDED:
            key = event.message_key
            self.say(key if key in ("math.zero", "math.limit") else "verify.unsupported", "warning")
            return
        result = job.result()
        if result.matched:
            self.say("verify.same", "success", value=result.values[0])
            self.badge.show()
        elif len(set(result.values)) > 1:
            self.say("verify.different", "danger", values="  |  ".join(result.values))
        else:
            self.say("verify.value", "secondary", value=result.values[0])
