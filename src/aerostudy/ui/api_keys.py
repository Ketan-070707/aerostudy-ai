"""Manage Windows credentials independently from online activation."""

import logging
from collections.abc import Callable

from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from aerostudy.security.credentials import CredentialError, Credentials
from aerostudy.ui.components import plain_label, primary_button, secondary_button, set_tone
from aerostudy.ui.context import UiContext

_log = logging.getLogger(__name__)


class ApiKeys(QDialog):
    def __init__(
        self,
        parent: QWidget,
        ctx: UiContext,
        store: Credentials,
        confirm: Callable[[str, str], bool],
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.confirm = confirm
        self.t = t = ctx.t
        self.setWindowTitle(t("online.title"))
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        title = plain_label(t("online.title"))
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        note = plain_label(t("online.notice"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.provider = QComboBox()
        self.provider.setAccessibleName(t("online.provider"))
        self.provider.addItem("OpenAI", "openai")
        self.provider.addItem("Anthropic", "anthropic")
        layout.addWidget(self.provider)
        self.field = QLineEdit()
        self.field.setEchoMode(QLineEdit.EchoMode.Password)
        self.field.setAccessibleName(t("online.placeholder"))
        self.field.setPlaceholderText(t("online.placeholder"))
        layout.addWidget(self.field)
        self.note = plain_label()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        buttons = QHBoxLayout()
        self.forget = secondary_button(t("online.forget"), self.remove)
        self.save = primary_button(t("online.save"), self.write)
        self.save.setDefault(True)
        self.save.setEnabled(False)
        buttons.addWidget(self.forget)
        buttons.addStretch()
        buttons.addWidget(secondary_button(t("online.close"), self.reject))
        buttons.addWidget(self.save)
        layout.addLayout(buttons)
        self.field.textChanged.connect(self.changed)
        self.provider.currentIndexChanged.connect(self.reset_field)
        self.finished.connect(self.reset_field)

    def reset_field(self) -> None:
        self.field.clear()
        self.note.clear()

    def changed(self, text: str) -> None:
        self.save.setEnabled(bool(text))
        self.note.clear()

    def write(self) -> None:
        secret = self.field.text()
        self.field.clear()
        try:
            self.store.save(str(self.provider.currentData()), secret)
        except CredentialError as exc:
            self.failure(exc)
            return
        set_tone(self.note, "success")
        self.note.setText(self.t("online.saved", name=self.provider.currentText()))

    def remove(self) -> None:
        self.reset_field()
        if not self.confirm(
            self.t("online.forget"), self.t("online.confirm", name=self.provider.currentText())
        ):
            return
        try:
            self.store.forget(str(self.provider.currentData()))
        except CredentialError as exc:
            self.failure(exc)
            return
        set_tone(self.note, "success")
        self.note.setText(self.t("online.forgotten", name=self.provider.currentText()))

    def failure(self, error: CredentialError) -> None:
        _log.warning("Credential action failed: %s", error.message_key)
        set_tone(self.note, "danger")
        self.note.setText(self.t(error.message_key))
