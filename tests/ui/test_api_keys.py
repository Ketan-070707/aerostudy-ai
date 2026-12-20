import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLineEdit

from aerostudy.security.credentials import Credentials
from aerostudy.ui.api_keys import ApiKeys
from tests.security.test_credentials import Memory
from tests.ui.conftest import Ui
from tests.ui.test_settings_screen import answer, screen_of


def test_settings_api_keys(
    ui: Ui, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    vault = Memory()
    monkeypatch.setattr(
        "aerostudy.ui.screens.settings.Credentials", lambda: Credentials(lambda: vault)
    )
    screen = screen_of(ui)
    screen.open_section("ai")
    original = ui.ctx.services.config.settings.ai

    def enter() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, ApiKeys)
        QTimer.singleShot(2000, dialog.reject)
        assert dialog.field.echoMode() == QLineEdit.EchoMode.Password
        dialog.field.setText("sensitive-marker")
        dialog.provider.setCurrentIndex(1)
        assert not dialog.field.text()
        dialog.field.setText("sensitive-marker")
        dialog.save.click()
        assert not dialog.field.text() and ("AeroStudy", "anthropic") in vault.values
        assert "sensitive-marker" not in dialog.note.text()
        dialog.confirm = answer(False)
        dialog.forget.click()
        assert vault.values
        dialog.confirm = answer(True)
        vault.stuck = True
        dialog.forget.click()
        assert dialog.note.text() == ui.ctx.t("online.deleteError")
        vault.stuck = False
        dialog.forget.click()
        assert not vault.values
        dialog.reject()

    QTimer.singleShot(0, enter)
    screen.api_keys.click()
    assert original == ui.ctx.services.config.settings.ai
    assert "sensitive-marker" not in caplog.text
    if ui.services.paths.config_file.exists():
        assert b"sensitive-marker" not in ui.services.paths.config_file.read_bytes()
