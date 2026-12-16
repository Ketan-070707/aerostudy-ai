import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.aeronautics import AeronauticsScreen
from tests.ui.conftest import Ui


@pytest.fixture
def lab(ui: Ui, qtbot: QtBot) -> AeronauticsScreen:
    ui.window.show()
    qtbot.waitExposed(ui.window)
    ui.window.activateWindow()
    qtbot.waitUntil(ui.window.isActiveWindow)
    QTest.keyClick(ui.window, Qt.Key.Key_5, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: ui.window.current_screen == "aeronautics")
    screen = ui.window.screens["aeronautics"]
    assert isinstance(screen, AeronauticsScreen)
    return screen


def test_example_and_edit(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    assert all(not field.text() for field in lab.fields.values())
    assert lab.values["lift"].text() == "—"
    QTest.mouseClick(lab.example, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: lab.values["lift"].text() == "11,74 kN")
    assert lab.values["drag"].text() == "1,47 kN"
    assert lab.values["ratio"].text() == "8,0"
    assert lab.values["mach"].text() == "0,191"
    assert lab.values["temperature"].text() == "288,15 K"
    lab.fields["speed"].setText("234 km/h")
    assert lab.values["lift"].text() == "—"
    lab.fields["altitude"].setText("5 km")
    qtbot.waitUntil(lambda: lab.values["lift"].text() == "7,05 kN")
    assert lab.values["temperature"].text() == "255,65 K"
    assert lab.values["height"].text() == "5\u202f000,0 m"
    lab.clear.click()
    assert not lab.fields["altitude"].text()
    assert lab.values["temperature"].text() == "—"


def test_english_example(ui: Ui, qtbot: QtBot) -> None:
    ui.services.translator.language = "en"
    screen = AeronauticsScreen(ui.ctx)
    qtbot.addWidget(screen)
    assert screen.header_texts()[0] == "Flight performance"
    screen.example.click()
    qtbot.waitUntil(lambda: screen.values["lift"].text() == "11.74 kN")
    assert screen.fields["cl"].text() == "0.28"
    assert screen.values["pressure"].text() == "101,325.0 Pa"
    assert screen.values["viscosity"].text() == "1.7894 \u00d7 10⁻⁵ Pa·s"


def test_altitude_alone_and_invalid_units(lab: AeronauticsScreen, ui: Ui, qtbot: QtBot) -> None:
    altitude = lab.fields["altitude"]
    QTest.keyClicks(altitude, "11000")
    QTest.keyClick(altitude, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: lab.values["temperature"].text() == "216,65 K")
    assert lab.values["lift"].text() == "—"
    altitude.setText("21 km")
    qtbot.waitUntil(lambda: lab.status.text() == ui.ctx.t("aero.badAltitude"))
    assert lab.values["temperature"].text() == "—"
    altitude.setText("10 kg")
    qtbot.waitUntil(lambda: lab.status.text() == ui.ctx.t("aero.invalidAltitude"))
    assert lab.values["pressure"].text() == "—"


def test_flow_and_forces_need_only_their_own_inputs(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    lab.fields["altitude"].setText("0 m")
    lab.fields["speed"].setText("65 m/s")
    qtbot.waitUntil(lambda: lab.values["mach"].text() == "0,191")
    assert lab.values["dynamic"].text() == "2\u202f587,8 Pa"
    assert lab.values["reynolds"].text() == lab.values["lift"].text() == "—"
    lab.fields["chord"].setText("150 cm")
    qtbot.waitUntil(lambda: lab.values["reynolds"].text() == "6\u202f674\u202f794")
    lab.fields["chord"].clear()
    lab.fields["area"].setText("16,2")
    lab.fields["cl"].setText("0,28")
    lab.fields["cd"].setText("0,035")
    qtbot.waitUntil(lambda: lab.values["ratio"].text() == "8,0")
    assert lab.values["reynolds"].text() == "—"


def test_underflow_is_not_interpreted_as_zero(lab: AeronauticsScreen, ui: Ui, qtbot: QtBot) -> None:
    lab.example.click()
    lab.fields["speed"].setText("1e-999 m/s")
    qtbot.waitUntil(lambda: lab.status.text() == ui.ctx.t("aero.invalid"))
    assert lab.values["mach"].text() == "—"


def test_zero_drag_and_obsolete_results(lab: AeronauticsScreen, ui: Ui, qtbot: QtBot) -> None:
    lab.example.click()
    lab.fields["cd"].setText("0")
    qtbot.waitUntil(lambda: lab.values["ratio"].text() == ui.ctx.t("aero.undefined"))
    assert lab.values["lift"].text() == "11,74 kN"
    lab.fields["speed"].setText("-1")
    qtbot.waitUntil(lambda: lab.status.text() == ui.ctx.t("aero.badSpeed"))
    assert lab.values["lift"].text() == "—"
    lab.example.click()
    lab.fields["cl"].setText("0,28 N")
    qtbot.waitUntil(lambda: lab.status.text() == ui.ctx.t("aero.invalidCoefficient"))
    assert lab.values["lift"].text() == "—"
