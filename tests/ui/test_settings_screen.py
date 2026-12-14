import json
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.config import ConfigStore
from aerostudy.ui.screens.settings import SECTIONS, SettingsScreen
from aerostudy.ui.theme import LIGHT
from tests.ui.conftest import Ui


def screen_of(ui: Ui) -> SettingsScreen:
    screen = ui.window.screens["settings"]
    assert isinstance(screen, SettingsScreen)
    return screen


def answer(value: bool) -> Callable[[str, str], bool]:
    def confirm(_title: str, _text: str) -> bool:
        return value

    return confirm


def saved(ui: Ui) -> dict[str, dict[str, object]]:
    """What is really in settings.json (not the cached object)."""
    data: dict[str, dict[str, object]] = json.loads(
        ui.services.paths.config_file.read_text(encoding="utf-8")
    )
    return data


def test_settings_is_at_the_bottom_and_opens_by_shortcut(ui: Ui, qtbot: QtBot) -> None:
    assert "settings" in ui.window.sidebar.buttons
    ui.window.show()
    qtbot.waitExposed(ui.window)
    handle = ui.window.windowHandle()
    assert handle is not None
    handle.requestActivate()
    qtbot.waitUntil(ui.window.isActiveWindow)
    QTest.keyClick(ui.window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    assert ui.window.current_screen == "settings"
    assert ui.window.header.title.text() == "Paramètres"
    assert [screen_of(ui).nav.item(i).text() for i in range(len(SECTIONS))] == [
        "Général",
        "Apparence",
        "IA locale",
        "Confidentialité",
        "Données et sauvegardes",
        "Raccourcis",
        "Diagnostic",
    ]


def test_profile_is_saved_and_shown_in_the_sidebar(ui: Ui) -> None:
    screen = screen_of(ui)
    screen.first_name.setText("  Ketan ")
    screen.first_name.editingFinished.emit()
    screen.study_track.setText("Aéro 2")
    screen.study_track.editingFinished.emit()
    assert saved(ui)["general"]["first_name"] == "Ketan"
    assert ui.window.sidebar.profile_name.text() == "Ketan"
    assert ui.window.sidebar.avatar.text() == "K"
    assert ui.window.sidebar.profile_detail.text() == "Aéro 2 · Local"


def test_theme_and_animations_apply_at_once_and_persist(ui: Ui) -> None:
    screen = screen_of(ui)
    screen.theme.setCurrentIndex(screen.theme.findData("light"))
    screen.theme.activated.emit(screen.theme.currentIndex())
    screen.reduce_animations.setChecked(True)
    assert ui.ctx.theme.tokens is LIGHT
    assert ui.ctx.theme.animation_ms == 0
    appearance = ConfigStore(ui.services.paths.config_file).load().appearance
    assert (appearance.theme, appearance.reduce_animations) == ("light", True)


def test_palette_theme_is_kept_like_the_settings(ui: Ui) -> None:
    next(c for c in ui.window.commands() if c.command_id == "theme.light").run()
    assert saved(ui)["appearance"]["theme"] == "light"
    assert screen_of(ui).theme.currentData() == "light"


def test_language_change_needs_a_restart(ui: Ui) -> None:
    screen = screen_of(ui)
    assert screen.restart_note.isHidden()
    screen.language.setCurrentIndex(screen.language.findData("en"))
    screen.language.activated.emit(screen.language.currentIndex())
    assert saved(ui)["general"]["language"] == "en"
    assert not screen.restart_note.isHidden()
    assert ui.ctx.t("screen.settings") == "Paramètres"  # interface unchanged until restart


def test_models_come_from_ollama_only(ui: Ui) -> None:
    screen = screen_of(ui)
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.ACTIVE, ("qwen3:8b", "nomic-embed-text")))
    items = [screen.chat_model.itemData(i) for i in range(screen.chat_model.count())]
    assert items == ["", "qwen3:8b", "nomic-embed-text"]
    screen.chat_model.setCurrentIndex(1)
    screen.chat_model.activated.emit(1)
    assert saved(ui)["ai"]["chat_model"] == "qwen3:8b"
    # The model disappears from Ollama: still shown, marked as missing, never silently changed.
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.ACTIVE, ("nomic-embed-text",)))
    assert screen.chat_model.currentText() == "qwen3:8b (n'est plus installé)"
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.UNAVAILABLE))
    assert "Ollama ne répond pas" in screen.models_note.text()


def test_invalid_url_is_refused(ui: Ui, monkeypatch: object) -> None:
    screen = screen_of(ui)
    errors: list[str] = []
    screen._show_error = errors.append  # type: ignore[method-assign]
    screen.ollama_url.setText("ftp://example")
    screen.ollama_url.editingFinished.emit()
    assert errors and "http://" in errors[0]
    assert screen.ollama_url.text() == "http://127.0.0.1:11434"
    assert ui.services.config.settings.ai.ollama_url == "http://127.0.0.1:11434"


def test_reset_section_asks_first(ui: Ui) -> None:
    screen = screen_of(ui)
    screen.backups_to_keep.setValue(3)
    screen.backups_to_keep.editingFinished.emit()
    assert ui.services.config.settings.data.backups_to_keep == 3
    screen.confirm = answer(False)
    assert not screen.reset_section("data")
    assert ui.services.config.settings.data.backups_to_keep == 3
    screen.confirm = answer(True)
    assert screen.reset_section("data")
    assert ui.services.config.settings.data.backups_to_keep == 10
    assert screen.backups_to_keep.value() == 10


def test_shortcut_change_conflict_and_reset(ui: Ui) -> None:
    screen = screen_of(ui)
    edits = screen.shortcut_edits
    assert not edits["new_tab"].isEnabled()  # reserved: no target yet
    edits["palette"].setKeySequence(QKeySequence("Ctrl+P"))
    assert screen.save_shortcut("palette")
    assert ui.window.shortcuts["palette"].key().toString() == "Ctrl+P"
    edits["help"].setKeySequence(QKeySequence("Ctrl+P"))
    assert not screen.save_shortcut("help")
    assert not screen.shortcut_error.isHidden()
    assert edits["help"].keySequence().toString() == "F1"  # refused: previous one shown
    screen.confirm = answer(True)
    assert screen.reset_section("shortcuts")
    assert ui.window.shortcuts["palette"].key().toString() == "Ctrl+K"


def test_backup_now_and_restore(ui: Ui, qtbot: QtBot) -> None:
    screen = screen_of(ui)
    before = screen.backup_list.count()
    assert before >= 1  # the start-up backup
    screen.start_backup()
    assert not screen.backup_button.isEnabled()
    qtbot.waitUntil(lambda: screen.backup_button.isEnabled(), timeout=10000)
    assert screen.backup_list.count() == before + 1
    assert screen.backup_status.text() == "Sauvegarde terminée."

    assert not screen.restore_button.isEnabled()  # nothing selected yet
    screen.backup_list.setCurrentRow(0)
    screen.confirm = answer(False)
    screen.restore_selected()
    assert screen.restore_button.isEnabled()  # refused: nothing happened
    screen.confirm = answer(True)
    screen.restore_selected()
    qtbot.waitUntil(lambda: screen.backup_button.isEnabled(), timeout=10000)
    assert screen.backup_status.text().startswith("Base restaurée.")
    reasons = [b.reason for b in ui.services.database.backups.list()]
    assert "pre-restore" in reasons
    assert ui.services.database.meta()  # the database is open again


def test_overview_shows_only_real_actions_and_no_figures(ui: Ui) -> None:
    from aerostudy.ui.components import KpiCard
    from aerostudy.ui.screens.overview import OverviewScreen

    overview = ui.window.screens["overview"]
    assert isinstance(overview, OverviewScreen)
    assert overview.findChildren(KpiCard) == []  # no figure without data
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.ACTIVE, ("qwen3:8b",)))
    assert not overview.profile_action.isHidden()
    assert not overview.model_action.isHidden()
    assert overview.palette_action.text() == "Rechercher une commande (Ctrl+K)"
    overview.model_action.click()
    assert ui.window.current_screen == "settings"
    assert screen_of(ui).current_section == "ai"
    screen_of(ui).first_name.setText("Ketan")
    screen_of(ui).first_name.editingFinished.emit()
    assert overview.profile_action.isHidden()
    ui.window.show_screen("overview")
    assert ui.window.header.title.text() == "Bonjour Ketan"
    ui.ctx.ai.status_changed.emit(AiStatus(AiState.UNAVAILABLE))
    assert overview.model_action.isHidden()


def test_arrow_images_exist_in_each_theme_colour() -> None:
    from pathlib import Path

    from aerostudy.ui.theme import DARK, chevron

    for tokens in (DARK, LIGHT):
        for direction in ("up", "down"):
            svg = Path(chevron(direction, tokens)).read_text(encoding="utf-8")
            assert f'stroke="{tokens.text_secondary}"' in svg
