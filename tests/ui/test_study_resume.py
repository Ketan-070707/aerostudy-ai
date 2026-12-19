"""Resume real study work in a second application window on a temporary profile."""

from collections.abc import Callable

from pytestqt.qtbot import QtBot

from aerostudy.exams.papers import Item
from aerostudy.ui.screens.mock_exam import MockExam
from aerostudy.ui.screens.sheets import SheetsScreen
from tests.ui.conftest import Ui
from tests.ui.test_library_screen import CORPUS, import_and_wait, screen_of


def test_unsaved_course_sheet_survives_close(make_ui: Callable[[], Ui], qtbot: QtBot) -> None:
    first = make_ui()
    first.window.show()
    import_and_wait(screen_of(first), qtbot, [CORPUS / "cm_mecanique_solide.pdf"])
    first.window.show_screen("sheets")
    sheet = first.window.screens["sheets"]
    assert isinstance(sheet, SheetsScreen)
    sheet.generate.click()
    qtbot.waitUntil(lambda: sheet.task is None, timeout=15000)
    sheet.editor.appendPlainText("## À retenir\n$M = F d$")
    text = sheet.editor.toPlainText()
    assert "Page 1" in text and "Page 2" in text
    assert sheet.editor.document().isModified()
    assert first.window.close()

    second = make_ui()
    second.window.show()
    assert second.window.current_screen == "sheets"
    reopened = second.window.screens["sheets"]
    assert isinstance(reopened, SheetsScreen)
    assert len(reopened.store.listing()) == 1
    reopened.saved.setCurrentIndex(1)
    assert reopened.editor.toPlainText() == text


def test_exam_keeps_deadline_answers_and_mark(make_ui: Callable[[], Ui], qtbot: QtBot) -> None:
    first = make_ui()
    first.window.show()
    first.window.show_screen("mock_exam")
    exam = first.window.screens["mock_exam"]
    assert isinstance(exam, MockExam)
    exam.populate(
        [
            Item("M", "open", 3, 5, "Définir", "Force ?", "Action"),
            Item("M", "mc", 1, 5, "Unité", "Force ?", "N", "N|Pa"),
        ]
    )
    exam.begin.click()
    qtbot.waitUntil(lambda: exam.job is None)
    assert exam.run
    deadline = exam.run.deadline
    exam.answer.setPlainText("Une action")
    exam.next_button.click()
    exam.options.setCurrentIndex(0)
    assert first.window.close()

    second = make_ui()
    second.window.show()
    assert second.window.current_screen == "mock_exam"
    resumed = second.window.screens["mock_exam"]
    assert isinstance(resumed, MockExam)
    assert resumed.run and resumed.run.deadline == deadline
    assert resumed.run.index == 1 and resumed.run.answers == ["Une action", "N"]
    resumed.previous.click()
    assert resumed.answer.toPlainText() == "Une action"
    resumed.close_paper()
    panel = resumed.review
    qtbot.waitUntil(lambda: panel.job is None)
    assert panel.result and panel.result.score is None
    panel.points.setValue(2)
    panel.save.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert panel.result.score == 15
