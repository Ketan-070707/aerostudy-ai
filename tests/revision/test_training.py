from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.exams.marking import Reviews
from aerostudy.exams.papers import Item, Papers, prepare
from aerostudy.revision.training import record, reports

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def test_progress(tmp_path: Path) -> None:
    db = Database(tmp_path / "training.db")
    try:
        migrate.upgrade(db.engine, "0012")
        migrate.upgrade(db.engine)
        assert not reports(db, NOW)
        for i, code in enumerate(["trig", "trig", "correct", "correct", "trig", "trig", "correct"]):
            record(db, "rotation", code, NOW + timedelta(days=i))
        old = reports(db, NOW + timedelta(days=1))[0]
        assert old.pending and old.score.total == 2
        report = reports(db, NOW + timedelta(days=6))[0]
        assert report.error == "trig" and report.count == 4
        assert report.recent_rate == pytest.approx(40)
        assert report.previous_rate == 100
        assert not report.pending and report.score.total == 7
    finally:
        db.close()


def test_exam_grade_replacement(tmp_path: Path) -> None:
    db = Database(tmp_path / "grades.db")
    try:
        migrate.upgrade(db.engine)
        now = int(NOW.timestamp())
        papers = Papers(db)
        run = papers.start(
            "A",
            prepare(
                [Item("Axes", "rotation", 1, 2, "M"), Item("Course", "open", 4, 2, "M", "Q", "K")],
                1,
            ),
            now,
        )
        papers.change(run, now, index=1)
        papers.change(run, now, answer="partial")
        assert reports(db, NOW) == []
        papers.change(run, now, finish=True)
        reviews = Reviews(db)
        reviews.correct(run.id)
        reviews.correct(run.id)
        assert len(reports(db, NOW)) == 1
        reviews.save(run.id, 1, 1)
        reviews.save(run.id, 1, 3)
        reviews.correct(run.id)
        results = reports(db, NOW)
        assert len(results) == 2
        assert sorted(r.score.percent for r in results) == [0, 75]
        assert all(r.score.total == 1 for r in results)
    finally:
        db.close()
