"""Synthetic input only. These tests never register a shortcut or open a device."""

import ctypes
from ctypes import wintypes
from typing import cast

import pytest
from PySide6.QtCore import QBuffer, QIODevice, QTimer
from PySide6.QtMultimedia import QAudioSource
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ui import dictation
from aerostudy.ui.dictation import Dictation, Interruption
from aerostudy.ui.screens.assistant import AssistantScreen
from aerostudy.ui.screens.sheets import SheetsScreen
from aerostudy.voice.recognition import MAX_BYTES
from tests.ui.conftest import Ui


class Input:
    stopped = False

    def reset(self) -> None:
        self.stopped = True

    def deleteLater(self) -> None:  # noqa: N802
        assert self.stopped


@pytest.fixture
def shortcuts(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    calls: list[bool] = []

    def register(hwnd: int, enable: bool) -> bool:
        calls.append(enable)
        return True

    monkeypatch.setattr(dictation, "hotkey", register)

    def available(size: str) -> bool:
        return True

    monkeypatch.setattr(dictation, "available", available)
    return calls


def test_unavailable(ui: Ui, monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(size: str) -> bool:
        return False

    monkeypatch.setattr(dictation, "available", unavailable)
    dialog = Dictation(ui.window, ui.ctx)
    assert not dialog.button.isEnabled()
    assert dialog.status.text() == ui.ctx.t("voice.install")


def test_reserved_shortcut(ui: Ui, monkeypatch: pytest.MonkeyPatch, shortcuts: list[bool]) -> None:
    def conflict(hwnd: int, enable: bool) -> bool:
        return False

    def unexpected(dialog: Dictation) -> None:
        pytest.fail("unexpected capture")

    monkeypatch.setattr(dictation, "hotkey", conflict)
    monkeypatch.setattr(Dictation, "open_input", unexpected)
    dialog = Dictation(ui.window, ui.ctx)
    dialog.button.click()
    assert not dialog.registered and dialog.audio is None
    assert dialog.status.text() == ui.ctx.t("voice.shortcut")


@pytest.mark.parametrize("global_key", [False, True])
def test_abort(
    ui: Ui, monkeypatch: pytest.MonkeyPatch, shortcuts: list[bool], global_key: bool
) -> None:
    source = Input()

    def open_input(dialog: Dictation) -> None:
        dialog.audio = cast(QAudioSource, source)
        dialog.pcm.extend(b"synthetic")

    monkeypatch.setattr(Dictation, "open_input", open_input)
    dialog = Dictation(ui.window, ui.ctx)
    dialog.show()
    dialog.button.click()
    if global_key:
        msg = wintypes.MSG()
        msg.message, msg.wParam = 0x0312, 0x4A11
        dialog.nativeEvent(b"windows_generic_MSG", ctypes.addressof(msg))
    else:
        dialog.close()
    assert not dialog.isVisible() and not dialog.pcm and dialog.task is None
    assert source.stopped and shortcuts == [True, False]


def test_insert_draft(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, shortcuts: list[bool]
) -> None:
    ui.window.show()
    ui.window.show_screen("assistant")
    screen = ui.window.screens["assistant"]
    assert isinstance(screen, AssistantScreen)
    screen.question.setText("Déjà là")
    source = Input()

    def open_input(dialog: Dictation) -> None:
        dialog.audio = cast(QAudioSource, source)
        stream = QBuffer(dialog)
        stream.setData(b"x" * (MAX_BYTES + 300))
        stream.open(QIODevice.OpenModeFlag.ReadOnly)
        dialog.stream = stream
        dialog.consume()

    def recognize(model: object, data: bytes, check: object) -> str:
        assert len(data) == MAX_BYTES and source.stopped
        assert shortcuts == [True, False]
        return "question dictée"

    def record() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, Dictation)
        QTimer.singleShot(5000, dialog.reject)
        dialog.button.click()

    monkeypatch.setattr(Dictation, "open_input", open_input)

    def load(size: str) -> object:
        return object()

    monkeypatch.setattr(dictation, "load", load)
    monkeypatch.setattr(dictation, "recognize", recognize)
    QTimer.singleShot(0, record)
    screen.dictate_button.click()
    assert screen.question.text() == "Déjà là question dictée"
    assert not screen.busy and not screen.messages


@pytest.mark.parametrize("speech", [True, False])
def test_interrupt_sheet(
    ui: Ui, monkeypatch: pytest.MonkeyPatch, shortcuts: list[bool], speech: bool
) -> None:
    ui.window.show()
    ui.window.show_screen("sheets")
    sheet = ui.window.screens["sheets"]
    assert isinstance(sheet, SheetsScreen)
    sheet.editor.setPlainText("Une force")
    source = Input()
    played: list[str] = []
    detected: list[bytes] = []
    outcomes: list[int] = []

    class Reader:
        def stop(self) -> None:
            played.append("stopped")

        def deleteLater(self) -> None:  # noqa: N802
            pass

    def toggle() -> None:
        played.append("started")
        monkeypatch.setattr(sheet, "speaker", Reader())

    def open_input(dialog: Dictation) -> None:
        dialog.audio = cast(QAudioSource, source)
        stream = QBuffer(dialog)
        stream.setData(b"x" * (dictation.WINDOW * 2))
        stream.open(QIODevice.OpenModeFlag.ReadOnly)
        dialog.stream = stream

    def detect(frame: bytes) -> bool:
        detected.append(frame)
        return speech

    def installed(name: str) -> object:
        return object()

    def start() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, Interruption)
        assert not played and not shortcuts
        dialog.finished.connect(outcomes.append)
        QTimer.singleShot(5000, dialog.reject)
        dialog.button.click()
        assert played == ["started"]
        dialog.consume()
        assert len(dialog.pcm) == dictation.WINDOW
        if not speech:
            QTimer.singleShot(300, dialog.reject)

    monkeypatch.setattr(dictation, "find_spec", installed)
    monkeypatch.setattr(dictation, "speech_detected", detect)
    monkeypatch.setattr(Dictation, "open_input", open_input)
    monkeypatch.setattr(sheet, "toggle_reading", toggle)
    QTimer.singleShot(0, start)
    sheet.interrupt.click()
    assert detected == [b"x" * dictation.WINDOW]
    assert outcomes == [int(speech)]
    assert played == ["started", "stopped"]
    assert source.stopped and shortcuts == [True, False]
    assert sheet.speaker is None and sheet.listener is None
