from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import Settings
from aerostudy.ui.screens import SCREENS, screens_by_group
from aerostudy.ui.sidebar import COLLAPSED_WIDTH, EXPANDED_WIDTH
from tests.ui.conftest import Ui


def test_short_window_preserves_navigation_and_profile(ui: Ui, qtbot: QtBot) -> None:
    window = ui.window
    sidebar = window.sidebar
    window.resize(1024, 640)
    window.show()
    qtbot.waitExposed(window)
    for collapsed in (False, True, False):
        sidebar.set_collapsed(collapsed, animate=False)
        QApplication.processEvents()
        assert all(button.isVisible() for button in sidebar.buttons.values())
        assert sidebar.profile.height() >= sidebar.profile.minimumSizeHint().height()
        assert sidebar.profile.geometry().bottom() < sidebar.height()
        assert sidebar.profile_name.isVisible() != collapsed
        assert not any(label.isVisible() for label in sidebar.section_labels)
    window.resize(1280, 800)
    qtbot.waitUntil(lambda: all(label.isVisible() for label in sidebar.section_labels))


def test_only_existing_screens_are_listed(ui: Ui) -> None:
    assert set(ui.window.sidebar.buttons) == {s.screen_id for s in SCREENS}
    assert [g for g, _ in screens_by_group()] == ["review", "labs", "organize"]
    assert all(b.isEnabled() for b in ui.window.sidebar.buttons.values())


def test_overview_is_shown_first_with_honest_greeting(ui: Ui) -> None:
    assert ui.window.current_screen == "overview"
    assert ui.window.sidebar.buttons["overview"].isChecked()
    assert ui.window.header.title.text() == "Bonjour"  # no first name yet: nothing invented
    assert "Ton espace de révision" in ui.window.header.subtitle.text()


def test_greeting_and_profile_use_the_settings(
    make_ui: Callable[[], Ui], qapp: QApplication
) -> None:
    first = make_ui()
    general = first.services.config.settings.general
    settings = first.services.config.settings
    from dataclasses import replace

    first.services.config.update(
        replace(settings, general=replace(general, first_name="Ketan", study_year="Aéro 2"))
    )
    first.window.close()
    first.ctx.ai.stop()
    first.ctx.events.close()
    first.services.shutdown()
    second = make_ui()
    assert second.window.header.title.text() == "Bonjour Ketan"
    assert second.window.sidebar.profile_name.text() == "Ketan"
    assert second.window.sidebar.profile_detail.text() == "Aéro 2 · Local"
    assert isinstance(Settings(), Settings)


def test_ctrl_b_collapses_and_expands_sidebar(ui: Ui, qtbot: QtBot) -> None:
    ui.ctx.theme.reduce_animations = True  # immediate, so the test does not wait
    ui.window.show()
    qtbot.waitExposed(ui.window)
    handle = ui.window.windowHandle()
    assert handle is not None
    handle.requestActivate()
    qtbot.waitUntil(ui.window.isActiveWindow)
    sidebar = ui.window.sidebar
    QTest.keyClick(ui.window, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert sidebar.collapsed and sidebar.width() == COLLAPSED_WIDTH
    button = sidebar.buttons["overview"]
    assert button.text() == "" and button.toolTip() == "Vue d'ensemble"
    assert not sidebar.brand.isVisible()
    QTest.keyClick(ui.window, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert not sidebar.collapsed and sidebar.width() == EXPANDED_WIDTH
    assert button.text() == "Vue d'ensemble"


def test_animated_collapse_reaches_target(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    sidebar = ui.window.sidebar
    with qtbot.waitSignal(sidebar.collapsed_changed):
        sidebar.toggle_button.click()
    qtbot.waitUntil(lambda: sidebar.width() == COLLAPSED_WIDTH, timeout=2000)
    qtbot.waitUntil(lambda: sidebar.buttons["overview"].text() == "", timeout=2000)


def test_window_state_is_restored(make_ui: Callable[[], Ui]) -> None:
    first = make_ui()
    first.ctx.theme.reduce_animations = True
    first.window.resize(1100, 700)
    first.window.move(40, 30)
    first.window.sidebar.set_collapsed(True, animate=False)
    before = first.window.geometry()
    first.window.close()  # closeEvent saves the state
    assert first.services.paths.window_state_file.is_file()
    second = make_ui()
    assert second.window.sidebar.collapsed
    assert second.window.geometry() == before
    assert second.window.current_screen == "overview"


def test_corrupted_window_state_falls_back_to_defaults(make_ui: Callable[[], Ui]) -> None:
    first = make_ui()
    path = first.services.paths.window_state_file
    first.window.close()
    path.write_bytes(b"\x00\xff garbage [window\ngeometry=@ByteArray(nope)\nscreen=nowhere\n")
    second = make_ui()
    assert second.window.current_screen == "overview"
    assert second.window.width() >= 1024


def test_ai_badge_follows_real_status(ui: Ui, qtbot: QtBot) -> None:
    badge = ui.window.header.badge
    assert badge.text() == "Vérification de l'IA locale…"
    cases = [
        (AiStatus(AiState.ACTIVE, ("qwen3:8b",)), "IA locale active", "success"),
        (AiStatus(AiState.UNAVAILABLE), "IA locale indisponible", "danger"),
        (AiStatus(AiState.NO_MODEL), "IA locale sans modèle", "warning"),
        (
            AiStatus(AiState.MODEL_MISSING, ("llama3:8b",), "qwen3:8b"),
            "Modèle IA introuvable",
            "warning",
        ),
    ]
    for status, text, tone in cases:
        ui.ollama.status = status
        with qtbot.waitSignal(ui.ctx.ai.status_changed, timeout=3000):
            assert ui.ctx.ai.refresh()
        assert badge.text() == text
        assert badge.property("tone") == tone
    assert "qwen3:8b" in badge.toolTip()


def test_overview_shows_services(ui: Ui, qtbot: QtBot) -> None:
    overview = ui.window.screens["overview"]
    with qtbot.waitSignal(ui.ctx.ai.status_changed, timeout=3000):
        ui.ctx.ai.refresh()
    text = overview.findChildren(type(ui.window.header.title))
    joined = " | ".join(label.text() for label in text)
    assert "IA locale active" in joined
    assert "dernière sauvegarde" in joined  # the start-up backup was made
    assert str(ui.services.paths.data_dir) in joined


def test_no_control_has_focus_frame_at_start(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    focus = ui.window.focusWidget()
    assert focus is not None and focus.objectName() == "ContentArea"


def test_collapsed_sidebar_keeps_toggle_visible(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    sidebar = ui.window.sidebar
    sidebar.set_collapsed(True, animate=False)
    qtbot.waitUntil(lambda: sidebar.toggle_button.geometry().right() < sidebar.width())
    assert not sidebar.logo.isVisible() and sidebar.toggle_button.isVisible()
