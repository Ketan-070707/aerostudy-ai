from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox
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
    screen.tabs.setCurrentIndex(2)
    assert screen.tabs.tabText(2) == "Level flight"
    screen.example.click()
    qtbot.waitUntil(lambda: screen.values["bestRatio"].text() == "14.91")
    assert screen.values["power"].text() == "77.79 kW"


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


@pytest.mark.parametrize(
    ("tab", "key", "expected"),
    [
        (1, "polarCd", "0,02853"),
        (2, "bestSpeed", "39,89 m/s"),
        (3, "vertical", "1,89 m/s"),
        (4, "radius", "248,74 m"),
        (5, "moment", "\u2212507,52 N·m"),
    ],
)
def test_performance_examples(
    lab: AeronauticsScreen, qtbot: QtBot, tab: int, key: str, expected: str
) -> None:
    lab.tabs.setCurrentIndex(tab)
    assert lab.values[key].text() == "—"
    lab.example.click()
    qtbot.waitUntil(lambda: lab.values[key].text() == expected)
    lab.clear.click()
    assert lab.values[key].text() == "—"


def test_polar_options_and_shared_inputs(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(2)
    lab.example.click()
    qtbot.waitUntil(lambda: lab.values["stall"].text() == "28,12 m/s")
    lab.method.setCurrentIndex(1)
    assert lab.values["bestSpeed"].text() == "—"
    assert lab.fields["k"].isHidden() and lab.fields["efficiency"].isVisible()
    lab.fields["efficiency"].setText("0,8")
    lab.fields["aspect"].setText("8")
    qtbot.waitUntil(lambda: lab.values["polarK"].text() == "0,04974")
    lab.tabs.setCurrentIndex(3)
    assert lab.fields["speed"].text() == "65"
    lab.fields["available"].setText("0 kW")
    qtbot.waitUntil(lambda: lab.values["vertical"].text().startswith("\u2212"))
    lab.fields["speed"].setText("10")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("aero.stalled"))
    assert lab.values["vertical"].text() == "—"


def test_bank_and_stale_results(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(4)
    lab.example.click()
    lab.fields["bank"].setText("0°")
    qtbot.waitUntil(lambda: lab.values["radius"].text() == lab.ctx.t("aero.straight"))
    lab.fields["bank"].setText("90")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("aero.badBank"))
    lab.fields["bank"].setText("1,0471975512 rad")
    lab.compute()
    lab.tabs.setCurrentIndex(5)
    lab.example.click()
    qtbot.waitUntil(lambda: lab.values["margin"].text() == "10,00 %")
    lab.fields["cg"].setText("40 %")
    qtbot.waitUntil(lambda: lab.values["margin"].text() == "\u22125,00 %")
    assert lab.status.text() == lab.ctx.t("aero.unstable")


def test_power_units_and_domain(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(3)
    lab.example.click()
    lab.fields["available"].setText("100000 W")
    lab.fields["mass"].setText("1200000 g")
    qtbot.waitUntil(lambda: lab.values["gradient"].text() == "2,91 %")
    lab.fields["available"].setText("100 kg")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("aero.invalidPower"))
    lab.fields["available"].setText("1000 kW")
    qtbot.waitUntil(lambda: lab.status.text() == lab.ctx.t("aero.steep"))
    assert lab.values["gradient"].text() == "—"


def test_polar_keeps_dimensionless_scale(lab: AeronauticsScreen, qtbot: QtBot) -> None:
    lab.tabs.setCurrentIndex(1)
    lab.example.click()
    qtbot.waitUntil(lambda: "polar" in lab.charts)
    lab.ctx.theme.apply("light")
    lab.ctx.theme.apply("dark")
    axis = lab.charts["polar"].graph.plot.getAxis("left")
    assert axis.autoSIPrefixScale == 1


def test_flight_exports_and_presets(
    lab: AeronauticsScreen, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dialogs: list[str] = []

    def confirm(parent: object, title: str, body: str) -> QMessageBox.StandardButton:
        dialogs.append(body)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", confirm)
    lab.load.click()
    qtbot.waitUntil(lambda: "thrust" in lab.charts)
    chart = lab.charts["power"]
    before = chart.graph.rows[0]
    chart.graph.plot.setXRange(40, 50)
    chart.reset.click()
    assert chart.graph.plot.viewRange()[0][0] < 35
    for suffix in ("png", "csv"):

        def choose(*args: object, ext: str = suffix) -> tuple[str, str]:
            return str(tmp_path / f"curve.{ext}"), ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
        getattr(chart, suffix).click()
    assert (tmp_path / "curve.png").read_bytes().startswith(b"\x89PNG")
    csv = (tmp_path / "curve.csv").read_text().splitlines()
    assert csv[0] == "V (m/s),P (kW)" and len(csv) == 1 + len(chart.graph.rows)
    lab.fields["mass"].setText("1300")
    assert chart.isHidden()
    qtbot.waitUntil(chart.isVisible)
    assert chart.graph.rows[0][0] > before[0]
    lab.aircraft.setCurrentIndex(2)
    lab.load.click()
    assert "https://cessna.txtav.com/" in dialogs[-1] and "17/12/2026" in dialogs[-1]
    assert lab.fields["mass"].text() == "3629" and lab.fields["area"].text() == "25,96"
    assert not lab.fields["k"].text() and chart.isHidden()
