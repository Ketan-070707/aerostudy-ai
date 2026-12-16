import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.maths import MathsScreen
from tests.ui.conftest import Ui


def test_mathematics(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aerostudy.ui.science.math_available", lambda: False)
    ui.window.show_screen("maths")
    screen = ui.window.screens["maths"]
    assert isinstance(screen, MathsScreen)
    field = screen.editor.field
    assert not screen.calculate.isEnabled()
    QTest.keyClicks(field, "2x")
    qtbot.waitUntil(lambda: screen.editor.preview_text() == r"2 \cdot x")
    assert screen.copy.isEnabled() and not screen.calculate.isEnabled()
    field.setText("2+")
    assert not screen.copy.isEnabled()
    qtbot.waitUntil(lambda: screen.editor.preview_text() == ui.ctx.t("math.syntax"))
    field.setText("1/2+1/3")
    QTest.keyClick(field, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: "5/6" in screen.result.text(), timeout=15000)
    field.setText("1/0")
    assert screen.result.isHidden()
    screen.calculate.click()
    qtbot.waitUntil(lambda: screen.result.text() == ui.ctx.t("math.zero"))
    field.setText("2+2")
    screen.calculate.click()
    field.setText("x")
    assert screen.task is None and screen.result.isHidden()
