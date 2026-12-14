import zipfile
from pathlib import Path

from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.app.gui import delete_data_after_shutdown
from aerostudy.ui.screens.diagnostics import DiagnosticsPanel, human_size
from aerostudy.ui.screens.privacy import DeleteConfirmation, PrivacyPanel, is_local_url
from aerostudy.ui.screens.settings import SettingsScreen
from tests.ui.conftest import Ui


def settings_of(ui: Ui) -> SettingsScreen:
    screen = ui.window.screens["settings"]
    assert isinstance(screen, SettingsScreen)
    return screen


def privacy_of(ui: Ui) -> PrivacyPanel:
    return settings_of(ui).privacy


def diagnostics_of(ui: Ui) -> DiagnosticsPanel:
    return settings_of(ui).diagnostics


def test_local_url_detection() -> None:
    assert is_local_url("http://127.0.0.1:11434")
    assert is_local_url("http://localhost:11434/")
    assert is_local_url("http://[::1]:11434")
    assert not is_local_url("http://192.168.1.20:11434")
    assert not is_local_url("https://ollama.example.com")


def test_remote_ollama_is_flagged(ui: Ui) -> None:
    panel = privacy_of(ui)
    assert panel.remote_warning.isHidden()
    ui.ctx.settings.update_section("ai", ollama_url="http://192.168.1.20:11434")
    assert not panel.remote_warning.isHidden()
    assert "192.168.1.20" in panel.remote_warning.text()


def test_export_from_the_interface(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    panel = privacy_of(ui)
    target = tmp_path / "out" / "mes-donnees"
    target.parent.mkdir()
    panel.choose_archive = lambda: target
    panel.start_export()
    assert not panel.export_button.isEnabled()
    qtbot.waitUntil(panel.export_button.isEnabled, timeout=10000)
    archive = target.with_suffix(".zip")
    assert archive.is_file()
    assert panel.export_status.text() == f"Archive créée : {archive}"
    with zipfile.ZipFile(archive) as zf:
        assert "aerostudy.db" in zf.namelist()


def test_export_cancelled_in_the_dialog_does_nothing(ui: Ui) -> None:
    panel = privacy_of(ui)
    panel.choose_archive = lambda: None
    panel.start_export()
    assert panel.export_button.isEnabled() and panel.export_status.isHidden()


def test_export_into_the_data_folder_explains_why(ui: Ui, qtbot: QtBot) -> None:
    panel = privacy_of(ui)
    panel.choose_archive = lambda: ui.services.paths.exports_dir / "x.zip"
    panel.start_export()
    qtbot.waitUntil(panel.export_button.isEnabled, timeout=10000)
    assert panel.export_status.text().startswith("L'archive ne peut pas être créée")


def test_delete_needs_the_typed_word(ui: Ui, qtbot: QtBot) -> None:
    dialog = DeleteConfirmation(ui.ctx)
    qtbot.addWidget(dialog)
    assert not dialog.delete_button.isEnabled()
    dialog.field.setText("supprimer")
    assert not dialog.delete_button.isEnabled()
    dialog.field.setText("SUPPRIMER")
    assert dialog.delete_button.isEnabled()


def test_refused_deletion_changes_nothing(ui: Ui) -> None:
    panel = privacy_of(ui)
    panel.confirm_delete = lambda: False
    ui.window.show()
    assert not panel.request_deletion()
    assert not ui.ctx.settings.delete_requested
    assert ui.window.isVisible()


def test_confirmed_deletion_closes_then_deletes_everything(ui: Ui, isolated_data_dir: Path) -> None:
    panel = privacy_of(ui)
    panel.confirm_delete = lambda: True
    ui.window.show()
    assert panel.request_deletion()
    assert ui.ctx.settings.delete_requested
    assert not ui.window.isVisible()  # the window closed itself
    assert not ui.services.paths.window_state_file.exists()  # nothing written on the way out
    ui.ctx.ai.stop()
    ui.ctx.events.close()
    assert delete_data_after_shutdown(ui.services) == []
    assert not isolated_data_dir.exists()


def test_diagnostics_show_real_measurements(ui: Ui, qtbot: QtBot, qapp: QApplication) -> None:
    settings_of(ui).open_section("diagnostics")
    ui.window.show_screen("settings")
    ui.window.show()
    panel = diagnostics_of(ui)
    qtbot.waitUntil(panel.timer.isActive)
    qtbot.waitUntil(
        lambda: panel.data_rows.values["total"][1].text() != "mesure en cours…", timeout=10000
    )
    assert panel.data_rows.values["database"][1].text().endswith(("o", "Ko", "Mo"))
    assert "schéma" in panel.service_rows.values["database"][1].text()
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.UNAVAILABLE))
    assert panel.service_rows.values["ollama"][1].text().startswith("IA locale indisponible")
    panel.copy_button.click()
    clipboard = qapp.clipboard().text()
    assert "Versions" in clipboard and "Python" in clipboard and "PySide6" in clipboard
    ui.window.show_screen("overview")
    assert not panel.timer.isActive()  # no sampling while hidden


def test_human_size() -> None:
    assert human_size(512, english=False) == "512 o"
    assert human_size(1536, english=False) == "1,5 Ko"
    assert human_size(3 * 1024**3, english=True) == "3.0 GB"


def test_shared_report_hides_secrets_and_user_name(ui: Ui) -> None:
    ui.ctx.settings.update_section("ai", ollama_url="http://me:hunter2@box:11434/?token=abc")
    panel = diagnostics_of(ui)
    report = panel.report()
    assert "hunter2" not in report and "token=abc" not in report
    assert "http://box:11434/" in report
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.UNAVAILABLE))
    assert "hunter2" not in panel.report()
    assert str(Path.home()) not in report
