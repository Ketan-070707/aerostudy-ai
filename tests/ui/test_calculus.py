import pytest
from pytestqt.qtbot import QtBot

from aerostudy.mathematics.calculus import ARITY
from aerostudy.ui.screens.calculus import FORMS
from aerostudy.ui.screens.maths import MathsScreen
from tests.ui.conftest import Ui


def test_examples_and_invalidations(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aerostudy.ui.screens.calculus.math_available", lambda: False)
    ui.window.show_screen("maths")
    screen = ui.window.screens["maths"]
    assert isinstance(screen, MathsScreen)
    screen.tabs.setCurrentIndex(1)
    page = screen.calculus
    assert {key: len(form[0]) for key, form in FORMS.items()} == ARITY
    for key in ARITY:
        page.mode.setCurrentIndex(page.mode.findData(key))
        assert not page.run.isEnabled()
        page.example.click()
        assert page.run.isEnabled()
        page.run.click()
        qtbot.waitUntil(lambda: page.task is None, timeout=15000)
        assert page.answer is not None, page.status.text()
        assert page.text.text() == page.answer.exact
        if key.startswith("ode"):
            assert "RK4" in page.numbers.text()
            assert page.plot is not None and not page.plot.isHidden()
            assert len(page.plot.rows) == 257
        page.fields[0].clear()
        assert not page.run.isEnabled() and not page.text.text() and not page.numbers.text()
    page.mode.setCurrentIndex(page.mode.findData("integral"))
    page.example.click()
    page.fields[0].setText("1/x")
    page.run.click()
    qtbot.waitUntil(lambda: page.task is None)
    assert page.status.text() == ui.ctx.t("calc.unsupported")
    page.example.click()
    page.run.click()
    page.mode.setCurrentIndex(0)
    assert page.answer is None and page.task is None
