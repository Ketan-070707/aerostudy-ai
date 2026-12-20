import pytest
from pytestqt.qtbot import QtBot

from aerostudy.mathematics.tools import ARITY
from aerostudy.ui.screens.calculus import ADVANCED
from aerostudy.ui.screens.maths import MathsScreen
from tests.ui.conftest import Ui


def test_math_tools(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aerostudy.ui.screens.calculus.math_available", lambda: False)
    ui.window.show_screen("maths")
    screen = ui.window.screens["maths"]
    assert isinstance(screen, MathsScreen)
    assert {k: len(v[0]) for group in ADVANCED.values() for k, v in group.items()} == ARITY
    for name, page in screen.tools.items():
        screen.tabs.setCurrentWidget(page)
        for key in ADVANCED[name]:
            page.mode.setCurrentIndex(page.mode.findData(key))
            assert not page.run.isEnabled()
            page.example.click()
            assert page.run.isEnabled()
            page.run.click()
            qtbot.waitUntil(lambda page=page: page.task is None, timeout=20000)
            assert page.answer is not None, (key, page.status.text())
            assert page.text.text() == page.answer.exact
            if name == "numeric":
                assert page.plot is not None and not page.plot.isHidden()
                assert len(page.plot.rows) == 201
            page.fields[0].clear()
            assert page.answer is None and not page.run.isEnabled()
    numeric = screen.tools["numeric"]
    numeric.mode.setCurrentIndex(numeric.mode.findData("spline"))
    numeric.example.click()
    numeric.fields[0].setText("1;1;2;3")
    numeric.run.click()
    qtbot.waitUntil(lambda: numeric.task is None)
    assert numeric.status.text() == ui.ctx.t("tools.nodes")
