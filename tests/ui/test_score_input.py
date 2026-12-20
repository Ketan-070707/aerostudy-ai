from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.score_input import ScoreInput
from tests.ui.conftest import Ui


def test_grade_stays_legible_and_editable_after_theme_change(ui: Ui, qtbot: QtBot) -> None:
    field = ScoreInput(ui.ctx.theme)
    qtbot.addWidget(field)
    field.setSingleStep(0.5)
    field.setValue(2)
    field.setSuffix(" / 3")
    field.show()
    for mode in ("light", "dark", "light"):
        ui.ctx.theme.apply(mode)
        tokens = ui.ctx.theme.tokens
        assert field.palette().base().color() == QColor(tokens.bg_elevated)
        assert field.palette().text().color() == QColor(tokens.text_primary)
        assert field.value() == 2
        QTest.keyClick(field, Qt.Key.Key_Up)
        assert field.value() == 2.5
        QTest.keyClick(field, Qt.Key.Key_Down)
        assert field.value() == 2
