from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.maths import MathsScreen
from tests.ui.conftest import Ui


def test_graph_from_shortcut(
    ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("aerostudy.ui.science.math_available", lambda: False)
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.activateWindow()
    qtbot.waitUntil(ui.window.isActiveWindow)
    QTest.keyClick(ui.window, Qt.Key.Key_4, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: ui.window.current_screen == "maths")
    screen = ui.window.screens["maths"]
    assert isinstance(screen, MathsScreen)
    field = screen.editor.field
    buttons = {b.text(): b for b in screen.editor.findChildren(QPushButton)}
    QTest.mouseClick(buttons["sin"], Qt.MouseButton.LeftButton)
    buttons["x"].click()
    assert field.text() == "sin(x)"
    field.selectAll()
    buttons["√"].click()
    assert field.text() == "sqrt(sin(x))"
    field.setText("1/x")
    qtbot.waitUntil(lambda: bool(screen.editor.preview_text()))
    preview = screen.editor.preview_text()
    screen.trace.click()
    assert screen.editor.preview_text() == preview
    graph = screen.graph
    qtbot.waitUntil(lambda: graph.job is None)
    assert graph.chart and graph.chart.isVisible() and graph.chart.breaks == {500}
    for button in graph.exports:
        path = tmp_path / ("courbe." + button.text().lower())

        def choose(*args: object, file: Path = path) -> tuple[str, str]:
            return str(file), ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
        button.click()
    assert (tmp_path / "courbe.png").read_bytes().startswith(b"\x89PNG")
    assert "\n\n" in (tmp_path / "courbe.csv").read_text()
    graph.x_min.setText("20")
    assert graph.chart.isHidden() and not graph.exports[0].isEnabled()
    QTest.keyClick(graph.x_min, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: graph.job is None)
    assert graph.status.text() == ui.ctx.t("plot.bounds")
    graph.x_min.setText("0")
    graph.draw()
    field.setText("x")
    assert graph.job is None and graph.isHidden()
