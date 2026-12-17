import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.mechanics import MechanicsScreen
from tests.ui.conftest import Ui


@pytest.fixture
def lab(ui: Ui, qtbot: QtBot) -> MechanicsScreen:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.activateWindow()
    qtbot.waitUntil(ui.window.isActiveWindow)
    QTest.keyClick(ui.window, Qt.Key.Key_6, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: ui.window.current_screen == "mechanics")
    lab = ui.window.screens["mechanics"]
    assert isinstance(lab, MechanicsScreen)
    return lab


def test_torsors(lab: MechanicsScreen, qtbot: QtBot) -> None:
    assert not lab.rows[0][0].text()
    lab.example.click()
    qtbot.waitUntil(lambda: "-20000" in lab.result.text())
    lab.target.setText("200 cm;0;0")
    assert not lab.result.text()
    qtbot.waitUntil(lambda: lab.task is None and bool(lab.result.text()))
    assert "M₁ = (0 ; 0 ; 0)" in lab.result.text()
    lab.target.setText("2 kg;0;0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("mech.invalid"))
    assert not lab.result.text()
    lab.tabs.setCurrentIndex(1)
    lab.example.click()
    qtbot.waitUntil(lambda: "(0 ; 3 ; 0) m/s" in lab.result.text())
    lab.tabs.setCurrentIndex(2)
    lab.example.click()
    qtbot.waitUntil(lambda: "-30000 W" in lab.result.text())


def test_pfs(lab: MechanicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(3)
    lab.example.click()
    qtbot.waitUntil(lambda: lab.result.text().count("5000 N") == 2)
    lab.rows[2][0].setText("0;0;0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("mech.incompatible"))
    lab.rows[0][0].setText("0;0;0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("mech.dependent"))
    lab.remove.click()
    lab.rows[1][1].setText("0;10 kN;0")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("mech.balanced"))
    lab.add.click()
    assert len(lab.rows) == 3 and not lab.result.text()
    lab.clear.click()
    assert not lab.rows[0][0].text()


def test_beam(lab: MechanicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(4)
    panel = lab.beam
    panel.example.click()
    qtbot.waitUntil(lambda: "m" in panel.plots and panel.plots["m"].isVisible())
    assert max(y for _, y in panel.plots["m"].graph.rows) == 10
    assert "5 kN" in panel.reactions.text()
    panel.add.click()
    assert not panel.plots["m"].isVisible()
    panel.rows[-1].kind.setCurrentIndex(1)
    panel.rows[-1].position.setText("1 m")
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("beam.redundant", degree=1))
    panel.remove.click()
    qtbot.waitUntil(lambda: panel.plots["m"].isVisible())
    panel.rows[0].kind.setCurrentIndex(1)
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("beam.unstable", degree=0))
    assert not panel.reactions.text()
    panel.example.click()
    panel.rows[-1].kind.setCurrentIndex(5)
    panel.rows[-1].position.setText("0")
    panel.rows[-1].a.setText("400 cm")
    panel.rows[-1].b.setText("-5 kN/m")
    qtbot.waitUntil(lambda: "10 kN" in panel.reactions.text())
    assert max(y for _, y in panel.plots["m"].graph.rows) == 10
    panel.length.setText("3")
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("beam.invalid"))
    lab.tabs.setCurrentIndex(0)
    assert lab.example.isVisible() and not panel.isVisible()


def test_strength(lab: MechanicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(5)
    panel = lab.strength
    panel.example.click()
    qtbot.waitUntil(lambda: "127,324 MPa" in panel.result.text())
    panel.fields["d"].setText("1 cm")
    qtbot.waitUntil(lambda: "127,324 MPa" in panel.result.text())
    panel.fields["force"].setText("-10 kN")
    qtbot.waitUntil(lambda: "-127,324 MPa" in panel.result.text())
    panel.case.setCurrentIndex(3)
    panel.shape.setCurrentIndex(0)
    panel.example.click()
    qtbot.waitUntil(lambda: "120 MPa" in panel.result.text())
    panel.case.setCurrentIndex(4)
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("strength.circular"))
    assert not panel.result.text()
    panel.shape.setCurrentIndex(2)
    panel.example.click()
    qtbot.waitUntil(lambda: "8,48826 MPa" in panel.result.text())
    panel.fields["r"].setText("5")
    qtbot.waitUntil(lambda: panel.status.text() == lab.ctx.t("strength.radius"))
    panel.clear.click()
    assert not panel.result.text() and not panel.properties.text()


def test_beam_editor(lab: MechanicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(4)
    panel = lab.beam
    panel.example.click()
    view = panel.canvas
    qtbot.waitUntil(lambda: panel.reactions.text() != "")
    initial = panel.entries()
    start = view.handle(2)
    end = view.handle(2)
    end.setX(view.pixel(1))
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(view, end)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=end)
    qtbot.waitUntil(lambda: "7,5 kN" in panel.reactions.text())
    assert float(panel.rows[2].position.text().replace(",", ".")) == pytest.approx(1, abs=0.01)
    panel.undo.click()
    assert panel.entries() == initial
    panel.redo.click()
    assert panel.entries() != initial
    QTest.keyClick(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert panel.entries() == initial
    for kind in ("roller", "couple", "force", "uniform"):
        panel.tool.setCurrentIndex(panel.tool.findData(kind))
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=end)
        assert panel.entries()[-1][0] == kind
        assert panel.rows[-1].position.text()
        panel.undo.click()
        assert panel.entries() == initial
    panel.rows[1].position.setText("3 m")
    assert not panel.redo.isEnabled()
    panel.undo.click()
    assert panel.entries() == initial
    panel.clear.click()
    assert not panel.length.text()
    panel.undo.click()
    assert panel.entries() == initial


def test_support_and_moment_keyboard(lab: MechanicsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(4)
    panel = lab.beam
    panel.example.click()
    view = panel.canvas
    qtbot.waitUntil(lambda: bool(panel.reactions.text()))
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.handle(1))
    QTest.keyClick(view, Qt.Key.Key_Left)
    assert panel.rows[1].position.text() == "3,96"
    panel.undo.click()
    panel.tool.setCurrentIndex(panel.tool.findData("couple"))
    p = view.handle(2)
    p.setX(view.pixel(1))
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=p)
    panel.rows[3].a.setText("4 kN·m")
    qtbot.waitUntil(lambda: "6 kN" in panel.reactions.text())
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.handle(3))
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert panel.rows[3].position.text() == "1,04"
    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert len(panel.rows) == 3
    panel.undo.click()
    assert panel.entries()[-1] == ("couple", "1,04", "4 kN·m", "")
