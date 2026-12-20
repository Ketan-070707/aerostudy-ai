"""Exercise the sheet reader without playing audio or opening a microphone."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtTextToSpeech import QTextToSpeech
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.sheets import SheetsScreen
from tests.ui.conftest import Ui


def test_reader(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    spoken: list[str] = []
    stopped: list[bool] = []
    original = QTextToSpeech

    class Reader(original):
        @staticmethod
        def availableEngines() -> list[str]:  # noqa: N802
            return ["winrt"]

        def __init__(self, engine: str, parent: SheetsScreen) -> None:
            assert engine == "winrt"
            super().__init__("mock", parent)

        def say(self, text: str) -> None:
            spoken.append(text)

        def stop(self, boundaryHint: object = None) -> None:  # noqa: N803
            stopped.append(True)

    monkeypatch.setattr("PySide6.QtTextToSpeech.QTextToSpeech", Reader)
    window = ui.window
    window.show()
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    window.show_screen("sheets")
    screen = window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    assert not screen.read.isEnabled()
    screen.editor.setPlainText("Une force")
    screen.read.click()
    assert spoken == ["Une force"]
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert stopped == [True]
    screen.read.click()
    screen.read.click()
    assert len(stopped) == 2
    screen.read.click()
    screen.editor.setPlainText("Un moment")
    assert len(stopped) == 3
    screen.read.click()
    window.show_screen("assistant")
    assert len(stopped) == 4
    window.show_screen("sheets")
    monkeypatch.setattr(Reader, "availableEngines", staticmethod(lambda: []))
    screen.read.click()
    assert screen.status.text() == ui.ctx.t("voice.error")
    assert screen.speaker is None
