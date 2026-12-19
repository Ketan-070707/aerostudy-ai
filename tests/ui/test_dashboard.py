from datetime import UTC, datetime, timedelta

from aerostudy.grades.book import Book, Entry
from aerostudy.revision.training import record
from aerostudy.revision.week import Agenda, Booking
from aerostudy.ui.screens.overview import OverviewScreen
from tests.ui.conftest import Ui


def test_overview_evidence(ui: Ui) -> None:
    screen = ui.window.screens["overview"]
    assert isinstance(screen, OverviewScreen)
    dash = screen.dashboard
    planner = dash.planner
    grades = dash.grades
    assert planner and grades
    now = datetime(2026, 12, 16, 12, tzinfo=planner.zone)
    day = now.date()
    dash.refresh(now)
    assert dash.exam.text() == ui.ctx.t("plan.noExam")
    grades.book = Book(
        grades.book.rules,
        [
            Entry("Maths", "Partiel", None, day + timedelta(days=3)),
            Entry("Confidentiel", "Partiel", 17, day, "Ma211", "future"),
            Entry("RDM", "TP", 0, day),
            Entry("Absent", "Partiel", None, day, None, "absent"),
        ],
    )
    planner.agenda = Agenda((Booking("RDM", "Flexion", now - timedelta(hours=1), 40, True),))
    record(ui.services.database.db, "rotation", "trig", datetime.now(UTC) - timedelta(seconds=10))
    screen.training.refresh()
    dash.refresh(now)
    assert "Maths" in dash.exam.text() and "3" in dash.exam.text()
    assert "Maths" in dash.reason.text() and "19/12/2026" in dash.reason.text()
    assert "Confidentiel" not in dash.results.text() and "0/20" in dash.results.text()
    assert "40" in dash.duration.text() and "Flexion" in dash.program.text()
    assert dash.activity.values[2] == 40
    assert "0" in dash.reason.text() and "1" in dash.reason.text()
    dash.requested.emit("planning")
    assert ui.window.current_screen == "planning"
    dash.requested.emit("grades")
    assert ui.window.current_screen == "grades"
