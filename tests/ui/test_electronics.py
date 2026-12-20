import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.electronics import ElectronicsScreen
from tests.ui.conftest import Ui


@pytest.fixture
def lab(ui: Ui, qtbot: QtBot) -> ElectronicsScreen:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.activateWindow()
    qtbot.waitUntil(ui.window.isActiveWindow)
    QTest.keyClick(ui.window, Qt.Key.Key_7, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: ui.window.current_screen == "electronics")
    screen = ui.window.screens["electronics"]
    assert isinstance(screen, ElectronicsScreen)
    return screen


def test_dc(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    assert not lab.netlist.toPlainText()
    lab.example.click()
    qtbot.waitUntil(lambda: "8 V" in lab.equivalent.text())
    assert "666,667 Ω" in lab.equivalent.text()
    assert "12 mA" in lab.equivalent.text()
    assert "-48 mW" in lab.branches.text()
    assert "out = 8 V" in lab.nodes.text()
    lab.port.setText("out out")
    assert not lab.equivalent.text()
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("dc.port"))
    lab.port.clear()
    lab.netlist.setPlainText("I1 0 a 2 mA\nR1 a 0 1,5 kΩ")
    qtbot.waitUntil(lambda: "a = 3 V" in lab.nodes.text())
    lab.netlist.appendPlainText("V1 a 0 3 V\nW1 a 0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("dc.short"))
    lab.clear.click()
    assert not lab.nodes.text() and not lab.branches.text()


def test_dc_errors(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    lab.netlist.setPlainText("R1 a 0 1 V")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("dc.line", line=1))
    lab.netlist.setPlainText("R1 a b 1000")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("dc.ground"))
    lab.netlist.setPlainText("V1 a 0 3")
    lab.port.setText("a 0")
    qtbot.waitUntil(lambda: lab.ctx.t("dc.ideal") in lab.equivalent.text())


def test_ac(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(1)
    lab.example.click()
    qtbot.waitUntil(lambda: "-45°" in lab.equivalent.text())
    assert "-3,0103 dB" in lab.equivalent.text()
    assert len(lab.charts["gain"].graph.rows) == 161
    assert lab.charts["gain"].graph.rows[80][0] == pytest.approx(159.154943)
    lab.frequency.setText("0")
    assert lab.charts["gain"].isHidden()
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("ac.frequencyError"))
    lab.port.clear()
    lab.frequency.setText("100 Hz")
    lab.netlist.setPlainText("I1 0 a 1 A @90\nR1 a 0 2")
    qtbot.waitUntil(lambda: "90°" in lab.nodes.text())
    lab.tabs.setCurrentIndex(0)
    assert not lab.netlist.toPlainText()
    lab.tabs.setCurrentIndex(1)
    assert "@90" in lab.netlist.toPlainText()


def test_series_step(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(2)
    panel = lab.transient
    panel.example.click()
    qtbot.waitUntil(lambda: "7,58545 V" in panel.reading.text(), timeout=15000)
    assert panel.charts[0].isVisible()
    panel.method.setCurrentIndex(1)
    assert "7,58545 V" in panel.reading.text()
    panel.kind.setCurrentIndex(1)
    panel.example.click()
    qtbot.waitUntil(lambda: panel.response is not None)
    assert panel.charts[0].graph.rows[0][1] == 12
    panel.kind.setCurrentIndex(2)
    panel.example.click()
    qtbot.waitUntil(lambda: panel.response is not None)
    assert "ζ = 0,5" in panel.status.text()
    panel.fields["R"].setText("0")
    assert not panel.charts[0].isVisible()
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("step.invalid"))
    panel.clear.click()
    assert not panel.reading.text()


def test_zener(lab: ElectronicsScreen, qtbot: QtBot) -> None:
    lab.diode_example.click()
    qtbot.waitUntil(lambda: "5,1 V" in lab.nodes.text())
    assert lab.ctx.t("diode.reverse") in lab.branches.text()
    assert "-6,9 mA" in lab.branches.text()
    lab.port.setText("out 0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("diode.port"))
    lab.port.clear()
    lab.netlist.setPlainText("V1 in 0 5 V\nR1 in out 1 kΩ\nD1 out 0 700 mV")
    qtbot.waitUntil(lambda: lab.ctx.t("diode.forward") in lab.branches.text())
    assert "4,3 mA" in lab.branches.text()
