"""« Importer depuis Moodle »: the student's own key, their courses, then a synchronisation.

The network is used only after a click (« Afficher mes cours », « Importer »), always in a
background task. The key is kept encrypted by Windows once Moodle has accepted it.
"""

from __future__ import annotations

import logging
from typing import Final

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from aerostudy.core.errors import AeroStudyError
from aerostudy.core.tasks import TaskContext, TaskHandle, TaskState
from aerostudy.integrations.moodle import (
    Course,
    MoodleClient,
    MoodleError,
    MoodleState,
    normalise_site,
)
from aerostudy.security.secrets import SecretStore
from aerostudy.ui.components import form_row, plain_label, secondary_button, set_tone, text_field
from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)

TOKEN_NAME: Final = "moodle_token"
POLL_MS: Final = 100
FINAL: Final = frozenset({TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED})


class MoodleDialog(QDialog):
    """Choose the courses; :attr:`client` and :attr:`chosen` are set when accepted."""

    def __init__(self, ctx: UiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        t = ctx.t
        paths = ctx.services.paths
        self.secrets = SecretStore(paths.secrets_dir)
        self.state = MoodleState.load(paths.moodle_state_file)
        self.client: MoodleClient | None = None
        self.chosen: list[Course] = []
        self._task: TaskHandle[tuple[MoodleClient, list[Course]]] | None = None
        self._typed_token = ""
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)

        self.setWindowTitle(t("moodle.title"))
        self.setObjectName("MoodleDialog")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        intro = plain_label(t("moodle.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        where = plain_label(t("moodle.key_where"))
        where.setObjectName("Caption")
        where.setWordWrap(True)
        layout.addWidget(where)

        form = QFormLayout()
        form.setSpacing(8)
        self.site = text_field(t("moodle.site_placeholder"), self.state.site)
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setAccessibleName(t("moodle.key"))
        form_row(form, t("moodle.site"), self.site)
        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        key_row.addWidget(self.token, 1)
        self.forget_button = secondary_button(t("moodle.forget"), self.forget_key)
        key_row.addWidget(self.forget_button)
        key_box = QWidget()
        key_box.setLayout(key_row)
        key_row.setContentsMargins(0, 0, 0, 0)
        form_row(form, t("moodle.key"), key_box)
        layout.addLayout(form)

        self.load_button = secondary_button(t("moodle.load"), self.load_courses)
        layout.addWidget(self.load_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.courses = QListWidget()
        self.courses.setAccessibleName(t("moodle.courses"))
        self.courses.setMinimumHeight(180)
        self.courses.setVisible(False)
        self.courses.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.courses, 1)
        self.status = plain_label()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        privacy = plain_label(t("moodle.privacy"))
        privacy.setObjectName("Caption")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)

        buttons = QDialogButtonBox()
        self.import_button = buttons.addButton(
            t("moodle.import"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.import_button.setObjectName("PrimaryButton")
        buttons.addButton(t("privacy.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        self.import_button.clicked.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setMinimumWidth(560)
        self._show_key_state()
        self._update_buttons()

    # ------------------------------------------------------------------ key

    def _show_key_state(self) -> None:
        saved = self.secrets.has(TOKEN_NAME)
        self.token.setPlaceholderText(
            self._ctx.t("moodle.key_saved" if saved else "moodle.key_placeholder")
        )
        self.forget_button.setVisible(saved)

    def _saved_key_for(self, site: str) -> str:
        """The saved key, only for the site it was accepted by (never sent elsewhere)."""
        try:
            same = bool(self.state.site) and normalise_site(site) == self.state.site
        except MoodleError:
            same = False
        return (self.secrets.load(TOKEN_NAME) or "") if same else ""

    def forget_key(self) -> None:
        self.secrets.delete(TOKEN_NAME)
        self.token.clear()
        self._say(self._ctx.t("moodle.forgotten"), "success")
        self._show_key_state()

    # ------------------------------------------------------------------ courses

    def load_courses(self) -> bool:
        """Ask Moodle for the courses (background task). ``False`` if nothing was asked."""
        t = self._ctx.t
        typed = self.token.text().strip()
        token = typed or self._saved_key_for(self.site.text())
        if not token:
            self._say(t("moodle.error.no_key"), "warning")
            return False
        try:
            client = MoodleClient(self.site.text(), token)
        except MoodleError as error:
            self._say(t(error.message_key, **error.params), "warning")
            return False
        self._typed_token = typed
        self._say(t("moodle.loading"), "secondary")
        self.load_button.setEnabled(False)

        def work(task: TaskContext) -> tuple[MoodleClient, list[Course]]:
            task.report(None, "")
            return client, client.courses()

        self._task = self._ctx.services.tasks.submit(t("moodle.task.courses"), work)
        self._timer.start()
        return True

    @property
    def busy(self) -> bool:
        return self._task is not None

    def _poll(self) -> None:
        handle = self._task
        if handle is None or handle.state not in FINAL:
            return
        self._timer.stop()
        self._task = None
        self.load_button.setEnabled(True)
        t = self._ctx.t
        if handle.state is not TaskState.SUCCEEDED:
            error = handle.error
            if isinstance(error, AeroStudyError):
                self._say(t(error.message_key, **error.params), "warning")
            else:
                _log.error("Moodle courses failed: %r", error)
                self._say(t("moodle.error.generic"), "warning")
            return
        client, courses = handle.result()
        self.client = client
        if self._typed_token:  # accepted by Moodle: kept, encrypted, for next time
            try:
                self.secrets.save(TOKEN_NAME, self._typed_token)
            except AeroStudyError as error:
                _log.warning("Moodle key not saved: %s", error.detail)
            self.token.clear()
            self._show_key_state()
        self.state.site = client.site
        self.state.save(self._ctx.services.paths.moodle_state_file)
        self._fill(courses)

    def _fill(self, courses: list[Course]) -> None:
        t = self._ctx.t
        self.courses.blockSignals(True)
        self.courses.clear()
        remembered = set(self.state.courses)
        for course in courses:
            item = QListWidgetItem(course.name)
            item.setData(Qt.ItemDataRole.UserRole, course)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if course.id in remembered else Qt.CheckState.Unchecked
            )
            self.courses.addItem(item)
        self.courses.blockSignals(False)
        self.courses.setVisible(True)
        self._say(
            t("moodle.found", count=len(courses)) if courses else t("moodle.no_course"),
            "success" if courses else "warning",
        )
        self._update_buttons()

    def _on_item_changed(self, _item: QListWidgetItem) -> None:
        self._update_buttons()

    def checked(self) -> list[Course]:
        found: list[Course] = []
        for row in range(self.courses.count()):
            item = self.courses.item(row)
            course = item.data(Qt.ItemDataRole.UserRole)
            if item.checkState() is Qt.CheckState.Checked and isinstance(course, Course):
                found.append(course)
        return found

    def _update_buttons(self) -> None:
        self.import_button.setEnabled(self.client is not None and bool(self.checked()))

    def _accept(self) -> None:
        chosen = self.checked()
        if self.client is None or not chosen:
            return
        self.chosen = chosen
        self.state.courses = [c.id for c in chosen]
        self.state.save(self._ctx.services.paths.moodle_state_file)
        self.accept()

    def reject(self) -> None:
        if self._task is not None:
            self._task.cancel()  # the answer, if it comes, is ignored
            self._task = None
        self._timer.stop()
        super().reject()

    def _say(self, text: str, tone: str) -> None:
        self.status.setText(text)
        set_tone(self.status, tone)


def ask_courses(ctx: UiContext, parent: QWidget | None) -> MoodleDialog | None:
    """The dialog once accepted, or ``None``."""
    dialog = MoodleDialog(ctx, parent)
    return dialog if dialog.exec() == QDialog.DialogCode.Accepted else None
