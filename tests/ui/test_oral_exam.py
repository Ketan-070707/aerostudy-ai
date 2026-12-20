"""Practice on genuine temporary exam records, without sound or a real microphone."""

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtTextToSpeech import QTextToSpeech
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.exams.papers import Item
from aerostudy.ui.dictation import Dictation
from aerostudy.ui.screens.exam_review import ExamReviewPanel
from aerostudy.ui.screens.mock_exam import MockExam
from aerostudy.ui.screens.oral_exam import OralExam
from tests.ui.conftest import Ui


@pytest.fixture
def submitted(ui: Ui, qtbot: QtBot) -> ExamReviewPanel:
    ui.window.show()
    ui.window.show_screen("mock_exam")
    screen = ui.window.screens["mock_exam"]
    assert isinstance(screen, MockExam)
    screen.populate(
        [
            Item("M", "mc", 2, 1, "Indice SI", "Unité de force ?", "N", "Pa|N"),
            Item("M", "open", 3, 1, "Définir", "Force ?", "Action mécanique"),
        ]
    )
    screen.begin.click()
    qtbot.waitUntil(lambda: screen.job is None)
    screen.close_paper()
    qtbot.waitUntil(lambda: screen.review.job is None)
    return screen.review


def test_viva_score(
    submitted: ExamReviewPanel, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    spoken: list[str] = []
    original = QTextToSpeech

    class Reader(original):
        @staticmethod
        def availableEngines() -> list[str]:  # noqa: N802
            return ["winrt"]

        def __init__(self, engine: str, parent: OralExam) -> None:
            assert engine == "winrt"
            super().__init__("mock", parent)

        def say(self, text: str) -> None:
            spoken.append(text)

    monkeypatch.setattr("PySide6.QtTextToSpeech.QTextToSpeech", Reader)
    assert submitted.run
    before = submitted.store.load(submitted.run.id)
    dialog = OralExam(submitted)
    dialog.setModal(True)
    dialog.show()
    dialog.activateWindow()
    qtbot.waitUntil(dialog.isActiveWindow)
    dialog.replay()
    assert "Unité de force" in spoken[0] and "Indice" not in spoken[0]
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    assert dialog.engine is None and dialog.isVisible()
    assert not dialog.submit.isEnabled()

    def dictate() -> None:
        mic = QApplication.activeModalWidget()
        assert isinstance(mic, Dictation)
        mic.text = "Pa"
        mic.accept()

    QTimer.singleShot(0, dictate)
    dialog.dictate.click()
    assert dialog.response.toPlainText() == "Pa"
    assert dialog.job is None
    dialog.submit.click()
    qtbot.waitUntil(lambda: dialog.job is None)
    assert "Indice SI" in spoken[-1] and not dialog.response.isReadOnly()
    dialog.response.setPlainText("N")
    dialog.submit.click()
    qtbot.waitUntil(lambda: dialog.job is None)
    assert dialog.next.isVisible() and not dialog.points.isVisible()
    dialog.next.click()
    assert "Action mécanique" not in spoken[-1]
    dialog.response.setPlainText("Interaction")
    for _ in range(2):
        dialog.submit.click()
        qtbot.waitUntil(lambda: dialog.job is None)
    assert "Action mécanique" in spoken[-1] and dialog.points.isVisible()
    dialog.points.setValue(1.5)
    dialog.next.click()
    assert "14/20" in spoken[-1] and "14/20" in dialog.title.text()
    assert submitted.store.load(submitted.run.id) == before
    dialog.leave.click()
    assert dialog.engine is None


def test_start_without_voice(submitted: ExamReviewPanel, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QTextToSpeech, "availableEngines", staticmethod(lambda: []))
    seen: list[bool] = []

    def dismiss() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, OralExam)
        seen.append(dialog.status.text() == submitted.ctx.t("voice.error"))
        dialog.leave.click()

    QTimer.singleShot(0, dismiss)
    submitted.spoken.click()
    assert seen == [True]
    submitted.oral.click()
    assert submitted.spoken.isHidden()
    submitted.oral.click()
    assert not submitted.spoken.isHidden()
