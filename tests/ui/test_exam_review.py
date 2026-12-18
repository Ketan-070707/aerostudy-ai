from pytestqt.qtbot import QtBot

from aerostudy.exams.papers import Item
from aerostudy.ui.screens.mock_exam import MockExam
from tests.ai.fake_provider import FakeProvider
from tests.ui.conftest import Ui


def test_review_and_oral(ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider(chunks=["Relis la définition."])
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model=fake.installed[0])
    ui.window.show()
    ui.window.show_screen("mock_exam")
    screen = ui.window.screens["mock_exam"]
    assert isinstance(screen, MockExam)
    screen.populate(
        [
            Item("M", "open", 3, 1, "Définir", "Force ?", "Action"),
            Item("M", "mc", 1, 1, "Unité", "Force ?", "N", "N|Pa"),
        ]
    )
    screen.begin.click()
    qtbot.waitUntil(lambda: screen.job is None)
    assert not screen.tabs.isTabEnabled(2)
    screen.answer.setPlainText("Une action")
    screen.close_paper()
    panel = screen.review
    qtbot.waitUntil(lambda: panel.job is None)
    assert panel.result and panel.result.score is None
    panel.advice.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert "Relis" in panel.detail.toPlainText()
    assert panel.result.score is None
    panel.points.setValue(2)
    panel.save.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert panel.result.score == 10
    assert not panel.store.plan()
    panel.approve.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert len(panel.store.plan()) == 2 and not panel.approve.isEnabled()
    panel.oral.click()
    assert "Action" not in panel.detail.toPlainText()
    panel.response.setPlainText("A")
    panel.check.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert "Définir" in panel.detail.toPlainText()
    panel.check.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert "Action" in panel.detail.toPlainText()
    panel.advance.click()
    assert "Pa" in panel.detail.toPlainText()
    panel.response.setPlainText("N")
    panel.check.click()
    qtbot.waitUntil(lambda: panel.job is None)
    assert panel.advance.isEnabled()
    panel.advance.click()
    assert panel.result.score == 10
