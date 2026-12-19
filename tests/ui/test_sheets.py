from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.sheets import SheetsScreen
from tests.ui.conftest import Ui
from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of


def test_actions_fit_short_window(ui: Ui, qtbot: QtBot) -> None:
    window = ui.window
    window.resize(1024, 640)
    window.show()
    window.show_screen("sheets")
    qtbot.waitExposed(window)
    screen = window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    fields = (
        screen.save,
        screen.saved,
        screen.output.button,
        screen.output.format_box,
        screen.read,
        screen.interrupt,
    )
    qtbot.waitUntil(lambda: all(w.width() >= w.minimumSizeHint().width() for w in fields))
    window.resize(1440, 900)
    qtbot.waitUntil(lambda: screen.save.y() == screen.read.y())


def test_editor(ui: Ui, qtbot: QtBot) -> None:
    window = ui.window
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    QTest.keyClick(window, Qt.Key.Key_9, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: window.current_screen == "sheets")
    screen = window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    screen.editor.setPlainText("# Test\n## Partie\nTexte")
    screen.save.click()
    assert len(screen.store.listing()) == 1
    screen.new.click()
    assert not screen.editor.toPlainText()
    screen.saved.setCurrentIndex(1)
    assert screen.editor.toPlainText().startswith("# Test")
    screen.tabs.setCurrentIndex(1)
    qtbot.waitUntil(lambda: len(screen.scene.items()) >= 3)


def test_extraction(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    import_and_wait(screen_of(ui), qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    ui.window.show_screen("sheets")
    screen = ui.window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    screen.generate.click()
    qtbot.waitUntil(lambda: screen.task is None, timeout=15000)
    assert "Document fictif rédigé" not in screen.editor.toPlainText()
    assert "Page 1" in screen.editor.toPlainText()
    assert "Page 2" in screen.editor.toPlainText()
    screen.save.click()
    screen.scope.setCurrentIndex(2)
    screen.raw.selectAll()
    selection = screen.raw.textCursor().selectedText()
    assert "Document fictif rédigé" in selection
    screen.generate.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert "Page 2" not in screen.editor.toPlainText()
    assert len(screen.store.listing()) == 1


def test_chapter_and_recovery(ui: Ui, qtbot: QtBot) -> None:
    from dataclasses import replace

    ui.window.show()
    import_and_wait(screen_of(ui), qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    ui.window.show_screen("sheets")
    screen = ui.window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    screen.editor.insertPlainText("# Brouillon")
    screen.units = [replace(u, chapter=str(i)) for i, u in enumerate(screen.units)]
    screen.scope.setCurrentIndex(1)
    screen.where.setCurrentIndex(1)
    screen.generate.click()
    qtbot.waitUntil(lambda: screen.task is None)
    text = screen.editor.toPlainText()
    assert "Page 2" in text and "Page 1" not in text
    assert screen.store.read(screen.store.listing()[0][0]) == "# Brouillon"
    screen.scope.setCurrentIndex(2)
    screen.generate.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert screen.status.text() == ui.ctx.t("sheets.missing")
    assert screen.editor.toPlainText() == text
