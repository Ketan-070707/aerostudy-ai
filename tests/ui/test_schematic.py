import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.electronics.dc import CircuitError
from aerostudy.ui.screens.circuit_input import calculate
from aerostudy.ui.screens.electronics import ElectronicsScreen
from aerostudy.ui.screens.schematic import Drawing, Element
from tests.ui.conftest import Ui


def test_endpoint_splits_wire_and_crossing_does_not() -> None:
    drawing = Drawing(
        (
            Element("W1", (0, 2), (8, 2)),
            Element("W2", (6, 0), (6, 6)),
            Element("R1", (4, 2), (4, 6), "2 kΩ"),
            Element("V1", (0, 2), (0, 6), "12 V"),
            Element("W3", (0, 6), (4, 6)),
            Element("R2", (6, 6), (10, 6), "1 kΩ"),
            Element("W4", (10, 6), (10, 9)),
            Element("W5", (4, 6), (4, 9)),
            Element("W6", (4, 9), (10, 9)),
        ),
        {(0, 6): "0", (8, 2): "in", (6, 0): "out"},
    )
    assert drawing.netlist() == "R1 in 0 2 kΩ\nV1 in 0 12 V\nR2 out 0 1 kΩ"
    assert calculate(drawing.netlist(), "")[1].volts["out"] == 0


def test_reject_ambiguous_connections() -> None:
    d = Drawing().added("R", (1, 2), (6, 2), "1 kΩ")
    for a, b in [((0, 2), (3, 2)), ((4, 1), (4, 4)), ((2, 2), (5, 2)), ((2, 2), (3, 3))]:
        with pytest.raises(CircuitError):
            d.added("W", a, b, "")
    with pytest.raises(CircuitError):
        Drawing((Element("W1", (1, 1), (5, 1)),), {(1, 1): "a", (5, 1): "b"}).netlist()


@pytest.fixture
def lab(ui: Ui, qtbot: QtBot) -> ElectronicsScreen:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.show_screen("electronics")
    screen = ui.window.screens["electronics"]
    assert isinstance(screen, ElectronicsScreen)
    screen.tabs.setCurrentIndex(3)
    return screen


def test_divider(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    panel = lab.editor
    panel.example.click()
    qtbot.waitUntil(lambda: "8 V" in panel.results.text())
    canvas = panel.canvas
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=canvas.pixel((12, 5)))
    panel.value.setText("1 kΩ")
    panel.apply.click()
    assert not panel.results.text()
    qtbot.waitUntil(lambda: "6 V" in panel.results.text())
    assert "6 mA" in panel.laws.text()
    panel.undo.click()
    qtbot.waitUntil(lambda: "8 V" in panel.results.text())
    panel.redo.click()
    panel.to_dc.click()
    assert lab.tabs.currentIndex() == 0
    qtbot.waitUntil(lambda: "out = 6 V" in lab.nodes.text())


def test_build_by_click(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    panel = lab.editor

    def click(kind: str, *points: tuple[int, int]) -> None:
        panel.tool.setCurrentIndex(panel.tool.findData(kind))
        for point in points:
            QTest.mouseClick(panel.canvas, Qt.MouseButton.LeftButton, pos=panel.canvas.pixel(point))

    panel.value.setText("5 V")
    click("V", (2, 2), (2, 8))
    panel.value.setText("1 kΩ")
    click("R", (2, 2), (10, 2))
    click("W", (10, 2), (10, 8))
    click("W", (10, 8), (2, 8))
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("dc.ground"))
    click("ground", (2, 8))
    qtbot.waitUntil(lambda: "5 V" in panel.results.text())
    click("label", (2, 2))
    panel.value.setText("input")
    panel.apply.click()
    qtbot.waitUntil(lambda: "input = 5 V" in panel.results.text())
    panel.clear.click()
    assert not panel.results.text()
    panel.undo.click()
    assert "input" in panel.drawing.netlist()


def test_transfer_and_keyboard(
    lab: ElectronicsScreen, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    panel = lab.editor
    lab.tabs.setCurrentIndex(0)
    lab.netlist.setPlainText("V1 x 0 42")
    lab.tabs.setCurrentIndex(3)
    panel.example.click()

    def decline(*args: object) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", decline)
    panel.to_dc.click()
    assert lab.tabs.currentIndex() == 3 and lab.netlist.toPlainText() == "V1 x 0 42"
    panel.to_ac.click()
    lab.frequency.setText("1000")
    qtbot.waitUntil(lambda: "8 V" in lab.nodes.text())
    lab.tabs.setCurrentIndex(3)
    view = panel.canvas
    view.cursor_point = (12, 5)
    QTest.keyClick(view, Qt.Key.Key_Return)
    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert "R2" not in panel.drawing.netlist()
    QTest.keyClick(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert "R2" in panel.drawing.netlist()


@pytest.mark.parametrize(
    ("kind", "value"), [("C", "1 nF"), ("L", "2 mH"), ("I", "2 mA"), ("D", "0.7 V"), ("Z", "5.1 V")]
)
def test_component_order(kind: str, value: str) -> None:
    d = Drawing().added(kind, (10, 6), (4, 6), value).named((4, 6), "0").named((10, 6), "a")
    assert d.netlist() == f"{kind}1 a 0 {value}"
