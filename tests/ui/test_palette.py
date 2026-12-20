from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from aerostudy.ui.palette import Command, fold, search
from aerostudy.ui.screens.settings import SECTIONS
from aerostudy.ui.theme import DARK, LIGHT
from tests.ui.conftest import Ui


def activate(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    handle = ui.window.windowHandle()
    assert handle is not None
    handle.requestActivate()
    qtbot.waitUntil(ui.window.isActiveWindow)


def noop() -> None:
    pass


def test_search_ignores_case_and_accents() -> None:
    commands = [
        Command("a", "Thème sombre", noop, keywords="apparence"),
        Command("b", "Aller à : Vue d'ensemble", noop),
        Command("c", "Mode sombre élevé", noop),
    ]
    assert fold("ÉcRaN Thème") == "ecran theme"
    assert [c.command_id for c in search(commands, "theme")] == ["a"]
    assert [c.command_id for c in search(commands, "SOMBRE")] == ["a", "c"]
    assert [c.command_id for c in search(commands, "sombre mode")] == ["c"]
    assert [c.command_id for c in search(commands, "apparence")] == ["a"]
    assert search(commands, "zzz") == []
    assert len(search(commands, "  ")) == 3


def test_ctrl_k_search_then_open_a_screen(ui: Ui, qtbot: QtBot) -> None:
    activate(ui, qtbot)
    QTest.keyClick(ui.window, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    palette = ui.window.command_palette
    assert palette is not None and palette.isVisible()
    QTest.keyClicks(palette.input, "vue ens")
    assert palette.results() == ["screen.overview"]
    QTest.keyClick(palette.input, Qt.Key.Key_Return)
    assert not palette.isVisible()
    assert ui.window.current_screen == "overview"


def test_palette_changes_theme(ui: Ui) -> None:
    palette = ui.window.open_palette()
    palette.input.setText("clair")
    assert palette.results()[0] == "theme.light"  # the others only match by keyword
    assert palette.run_current()
    assert ui.ctx.theme.tokens is LIGHT
    palette = ui.window.open_palette()
    palette.input.setText("theme sombre")
    palette.run_current()
    assert ui.ctx.theme.tokens is DARK


def test_palette_keyboard_navigation_and_no_result(ui: Ui) -> None:
    palette = ui.window.open_palette()
    total = len(palette.results())
    assert total == len(ui.window.commands())
    QTest.keyClick(palette.input, Qt.Key.Key_Up)
    assert palette.list.currentRow() == total - 1
    QTest.keyClick(palette.input, Qt.Key.Key_Down)
    assert palette.list.currentRow() == 0
    palette.input.setText("introuvable")
    assert palette.results() == [] and not palette.empty.isHidden()
    assert not palette.run_current()


def test_palette_lists_only_real_commands(ui: Ui) -> None:
    ids = {c.command_id for c in ui.window.commands()}
    assert ids == {
        "screen.overview",
        "screen.library",
        "screen.assistant",
        "screen.maths",
        "screen.aeronautics",
        "screen.mechanics",
        "screen.electronics",
        "screen.flashcards",
        "screen.sheets",
        "screen.exercises",
        "screen.mock_exam",
        "screen.planning",
        "screen.grades",
        "theme.light",
        "theme.dark",
        "theme.system",
        "sidebar.toggle",
        "notifications.open",
        "shortcuts.help",
        "screen.settings",
        *(f"settings.{section}" for section in SECTIONS),
    }


def test_f1_lists_bound_shortcuts_only(ui: Ui, qtbot: QtBot) -> None:
    activate(ui, qtbot)
    QTest.keyClick(ui.window, Qt.Key.Key_F1)
    rows = dict(ui.window.shortcut_rows())
    assert rows == {
        "Ouvrir la recherche": "Ctrl+K",
        "Replier ou déplier la barre latérale": "Ctrl+B",
        "Aller à : Vue d'ensemble": "Ctrl+1",
        "Aller à : Bibliothèque": "Ctrl+2",
        "Aller à : Assistant": "Ctrl+3",
        "Aller à : Maths": "Ctrl+4",
        "Aller à : Aéronautique": "Ctrl+5",
        "Aller à : Mécanique": "Ctrl+6",
        "Aller à : Électronique": "Ctrl+7",
        "Aller à : Flashcards": "Ctrl+8",
        "Aller à : Fiches": "Ctrl+9",
        "Annuler la génération en cours": "Esc",
        "Aide des raccourcis": "F1",
        "Ouvrir les paramètres": "Ctrl+,",
    }
    assert "Nouvel onglet" not in rows  # reserved, not bound yet
    dialog = ui.window.findChild(type(ui.window.show_shortcut_help()))
    assert dialog is not None
    assert any(isinstance(w, QLabel) and w.text() == "F1" for w in dialog.findChildren(QLabel))


def test_changed_shortcut_is_used_after_rebind(ui: Ui, qtbot: QtBot) -> None:
    ui.services.shortcuts.set("toggle_sidebar", "Ctrl+Shift+B")
    ui.window.bind_shortcuts()
    ui.ctx.theme.reduce_animations = True
    activate(ui, qtbot)
    QTest.keyClick(ui.window, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert not ui.window.sidebar.collapsed
    modifiers = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    QTest.keyClick(ui.window, Qt.Key.Key_B, modifiers)
    assert ui.window.sidebar.collapsed
