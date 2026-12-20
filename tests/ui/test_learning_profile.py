from datetime import UTC, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from aerostudy.revision.profile import Preferences
from aerostudy.revision.week import Agenda, Booking
from aerostudy.ui.profile import LearningProfile, LocalPreferences
from aerostudy.ui.screens.assistant import AssistantScreen
from aerostudy.ui.screens.overview import OverviewScreen
from tests.ui.conftest import Ui


def test_local_profile(ui: Ui) -> None:
    window = ui.window
    window.show()
    window.show_screen("overview")
    overview = window.screens["overview"]
    assistant = window.screens["assistant"]
    assert isinstance(overview, OverviewScreen) and isinstance(assistant, AssistantScreen)
    planner = overview.dashboard.planner
    assert planner
    planner.agenda = Agenda(
        (Booking("RDM", "Secret", datetime.now(UTC) - timedelta(days=1), 40, True),)
    )

    def edit() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, LearningProfile)
        QTimer.singleShot(2000, dialog.reject)
        name, total = dialog.table.item(0, 0), dialog.table.item(0, 3)
        assert name and name.text() == "RDM"
        assert total and total.text() == "40"
        dialog.mode.setCurrentIndex(dialog.mode.findData("teacher"))
        dialog.level.setCurrentIndex(dialog.level.findData("expert"))
        assert dialog.level.currentText() in dialog.summary.text()
        dialog.save.click()

    QTimer.singleShot(0, edit)
    overview.dashboard.profile_button.click()
    path = window.preferences.path
    assert b"Secret" not in path.read_bytes() and b"RDM" not in path.read_bytes()
    assert LocalPreferences(path).current == Preferences("teacher", "expert")
    assert assistant.mode.currentData() == "teacher"
    assistant.question.setText("Draft")
    assistant.set_preferred_mode("socratic")
    assert assistant.mode.currentData() == "teacher"
    assistant.new_conversation()
    assert assistant.mode.currentData() == "socratic"


def test_existing_conversation_keeps_mode(ui: Ui) -> None:
    assistant = ui.window.screens["assistant"]
    assert isinstance(assistant, AssistantScreen)
    saved = assistant.assistant.create(mode_key="teacher")
    assistant.open_conversation(saved)
    assistant.set_preferred_mode("socratic")
    assert assistant.mode.currentData() == "teacher"
    assistant.new_conversation()
    assert assistant.mode.currentData() == "socratic"
    assistant.open_conversation(saved)
    assert assistant.mode.currentData() == "teacher"


def test_no_profile_invented_for_new_or_invalid_setup(ui: Ui) -> None:
    assistant = ui.window.screens["assistant"]
    assert isinstance(assistant, AssistantScreen)
    assert assistant.profile_summary() == ""
    ui.window.preferences.available = False
    assert assistant.profile_summary() == ""


def test_invalid_or_stale(tmp_path: Path) -> None:
    p = tmp_path / "prefs.json"
    store = LocalPreferences(p)
    p.write_bytes(b"broken")
    assert not store.save(Preferences())
    other = LocalPreferences(p)
    assert not other.available and not other.save(Preferences())
    assert p.read_bytes() == b"broken"
