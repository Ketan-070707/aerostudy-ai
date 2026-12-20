from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from aerostudy.revision.week import Agenda
from aerostudy.ui.screens.planning import BookingEditor, Planning
from tests.ui.conftest import Ui


def test_planning(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    ui.window.show_screen("planning")
    screen = ui.window.screens["planning"]
    assert isinstance(screen, Planning)

    def create() -> None:
        editor = QApplication.activeModalWidget()
        assert isinstance(editor, BookingEditor)
        editor.subject.setText("Maths")
        editor.minutes.setValue(30)
        QTimer.singleShot(1500, editor.reject)
        editor.save.click()
        if editor.note.text():
            raise AssertionError(editor.note.text())

    QTimer.singleShot(0, create)
    screen.add.click()
    first = screen.agenda.sessions[0]
    assert first.minutes == 30
    screen.move_booking(first, screen.monday + timedelta(days=1), 600, 50)
    assert screen.agenda.sessions[0].minutes == 50
    assert Agenda.decode(screen.path.read_bytes()) == screen.agenda
    monday = screen.monday
    screen.next_button.click()
    assert screen.monday == monday + timedelta(days=7)
    screen.previous.click()
    assert screen.monday == monday


def test_drag_and_import(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    from aerostudy.revision.week import Booking
    from aerostudy.ui.screens.planning import local_start

    ui.window.show()
    ui.window.show_screen("planning")
    screen = ui.window.screens["planning"]
    assert isinstance(screen, Planning)
    item = Booking("RDM", "Flexion", local_start(screen.monday, 540, screen.zone), 30)
    assert screen.commit(screen.agenda.put(item))
    qtbot.waitUntil(lambda: bool(screen.timeline.rectangles))
    rect = screen.timeline.rectangles[0][0]
    start = rect.center()
    QTest.mousePress(screen.timeline, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseRelease(
        screen.timeline, Qt.MouseButton.LeftButton, pos=start + QPoint(rect.width() + 6, 84)
    )
    moved = screen.agenda.sessions[0]
    assert moved.start.astimezone(screen.zone).hour == 10
    assert moved.start.astimezone(screen.zone).weekday() == 1
    screen.timeline.repaint()
    edge = screen.timeline.rectangles[0][0].bottomLeft() + QPoint(10, -2)
    QTest.mousePress(screen.timeline, Qt.MouseButton.LeftButton, pos=edge)
    QTest.mouseRelease(screen.timeline, Qt.MouseButton.LeftButton, pos=edge + QPoint(0, 28))
    assert screen.agenda.sessions[0].minutes == 50
    path = tmp_path / "demo.ics"
    path.write_bytes(
        b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nDTSTART:20260101T090000Z\nDURATION:PT1H\nRRULE:FREQ=DAILY;COUNT=3\nEND:VEVENT\nEND:VCALENDAR"
    )

    def accept() -> None:
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            button = dialog.button(QMessageBox.StandardButton.Yes)
            assert button
            button.click()
        elif screen.job:
            QTimer.singleShot(15, accept)

    screen.read(path)
    QTimer.singleShot(0, accept)
    qtbot.waitUntil(lambda: screen.job is None, timeout=5000)
    assert len(screen.agenda.busy) == 3
    assert Agenda.decode(screen.path.read_bytes()) == screen.agenda
