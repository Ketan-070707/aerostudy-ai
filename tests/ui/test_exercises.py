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


def test_targeted_retry(ui: Ui, qtbot: QtBot) -> None:
    from aerostudy.exams.exercises import TOPICS
    from aerostudy.ui.screens.overview import OverviewScreen

    ui.window.show()
    ui.window.show_screen("exercises")
    screen = ui.window.screens["exercises"]
    assert isinstance(screen, ExercisesScreen)
    screen.topic.setCurrentIndex(TOPICS.index("rotation"))
    screen.start.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert screen.active and screen.active.trap
    screen.response.setText(f"{screen.active.trap} m")
    for _ in range(2):
        screen.check.click()
        qtbot.waitUntil(lambda: screen.task is None)
    ui.window.show_screen("overview")
    view = ui.window.screens["overview"]
    assert isinstance(view, OverviewScreen)
    assert view.training.rows[0].score.total == 1
    assert ui.ctx.t("exo.trig").split(" · ")[-1] in view.training.error.text()
    view.training.practice.click()
    qtbot.waitUntil(lambda: screen.task is None)
    assert ui.window.current_screen == "exercises"
    assert screen.active and screen.active.topic == "rotation" and screen.seed.value() == 2
