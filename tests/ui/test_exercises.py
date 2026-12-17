from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.exercises import ExercisesScreen
from tests.ui.conftest import Ui


def test_attempt(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    ui.window.show_screen("exercises")
    screen = ui.window.screens["exercises"]
    assert isinstance(screen, ExercisesScreen)
    screen.timed.setChecked(True)
    screen.seed.setValue(42)
    screen.start.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert screen.active is not None
    assert screen.tick.isActive()
    screen.hint.click()
    assert screen.help_text.text()
    assert not screen.solution.isVisible()
    screen.response.setText("0 N·m")
    screen.check.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert screen.solution.isVisible() and not screen.tick.isActive()
    assert screen.active.answer in screen.solution.text()
    screen.response.setText(screen.active.answer)
    screen.check.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert screen.result.text() == ui.ctx.t("exo.correct")
