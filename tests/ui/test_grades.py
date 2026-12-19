from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.grades.book import Store
from aerostudy.ui.screens.grade_import import ImportDialog
from aerostudy.ui.screens.grades import GradesScreen
from tests.ui.conftest import Ui


def test_grades(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    ui.window.show()
    ui.window.show_screen("grades")
    page = ui.window.screens["grades"]
    assert isinstance(page, GradesScreen)
    page.score.setText("12")
    page.add.click()
    assert page.book.report().mean == 12
    page.kind.setCurrentIndex(1)
    page.score.setText("15")
    page.state.setCurrentIndex(1)
    page.add.click()
    assert page.book.report().mean == 12
    assert page.book.report(True).mean == 13.2
    page.tabs.setCurrentIndex(2)
    page.sim_kind.setCurrentText("TP")
    page.compute.click()
    assert "18" in page.answer.text()
    page.tabs.setCurrentIndex(0)
    page.grid.selectRow(1)
    page.edit.click()
    page.state.setCurrentIndex(0)
    page.add.click()
    assert page.book.report().mean == 13.2
    page.tabs.setCurrentIndex(3)
    assert page.plot.rows == [(1, 12), (2, 13.2)]
    page.tabs.setCurrentIndex(0)
    page.state.setCurrentIndex(2)
    page.add.click()
    assert page.book.absences == (1, 0)
    path = tmp_path / "test.csv"
    path.write_text("libelle;type;note\nMa211;TP;13,5")

    def accept() -> None:
        dialog = QApplication.activeModalWidget()
        if not isinstance(dialog, ImportDialog):
            if page.job:
                QTimer.singleShot(25, accept)
            return
        assert dialog.commit.isEnabled()
        dialog.columns[0].setCurrentIndex(0)
        assert not dialog.commit.isEnabled()
        dialog.columns[0].setCurrentIndex(1)
        dialog.preview()
        dialog.commit.click()

    page.read(path)
    QTimer.singleShot(10, accept)
    qtbot.waitUntil(lambda: page.job is None, timeout=10000)
    saved = Store(page.store.path).load()
    assert len(saved.entries) == 4
    assert saved.entries[-1].score == 13.5
