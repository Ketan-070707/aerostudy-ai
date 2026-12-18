import os
import subprocess
import sys
from pathlib import Path

import pytest

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.exams.papers import Item, PaperError, Papers, parse_analysis, prepare, stats

ITEMS = [
    Item("Statique", "moment", 4, 2, "Produit vectoriel"),
    Item("Cours", "open", 2, 3, "Définir", "Définir un couple.", "Moment seul."),
]


def test_schema() -> None:
    rows = parse_analysis(
        '[{"section":"A","topic":"lift","points":2,"minutes":3,"method":"pression"}]'
    )
    assert rows[0].topic == "lift"
    for data in (
        "[]",
        "untrusted",
        '[{"topic":"unknown"}]',
        '[{"topic":"moment","section":"A","minutes":2,"points":-1,"method":"M"}]',
    ):
        with pytest.raises(PaperError):
            parse_analysis(data)
    for item in (
        Item("", "moment", 1, 1, "a"),
        Item("A", "mc", 1, 2, "M", "?", "A", "A|A"),
        Item("A", "open", 1, 3, "a"),
    ):
        with pytest.raises(PaperError):
            item.validate()


def test_counts() -> None:
    report = stats([ITEMS, ITEMS + ITEMS])
    assert report.count == 2 and report.points["Statique"] == 12
    assert report.frequency["moment"] == 2
    assert report.methods["Produit vectoriel"] == 3


def test_crash(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    db = Database(path)
    migrate.upgrade(db.engine, "0010")
    with db.engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO revision_sheets VALUES(1,'Old','Keep')")
    migrate.upgrade(db.engine)
    with db.engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT markdown FROM revision_sheets").scalar() == "Keep"
    papers = Papers(db)
    papers.save_analysis("a", "A", ITEMS)
    papers.save_analysis("a", "A", ITEMS)
    assert papers.summary().count == 1
    assert papers.analysis("a") == ITEMS
    run = papers.start("A", prepare(ITEMS, 42), 1000)
    assert run.remaining(1001) == 299
    db.close()
    code = """import os,sys
from pathlib import Path
from aerostudy.database.engine import Database
from aerostudy.exams.papers import Papers
store=Papers(Database(Path(sys.argv[1])))
run=store.latest()
store.change(run,1002,answer="42 N·m")
store.change(run,1003,index=1)
store.change(run,1004,answer="brouillon")
os._exit(17)
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(path)],
        check=False,
        timeout=30,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    assert result.returncode == 17
    reopened = Database(path)
    try:
        papers = Papers(reopened)
        saved = papers.latest()
        assert saved and saved.index == 1 and saved.answers == ["42 N·m", "brouillon"]
        assert saved.items == run.items and saved.remaining(1010) == 290
        with pytest.raises(PaperError):
            papers.change(run, 1010, answer="stale")
        with pytest.raises(PaperError):
            papers.start("B", prepare(ITEMS, 2), 1020)
        with pytest.raises(PaperError):
            papers.change(saved, 1300, answer="late")
        papers.change(saved, 1300, finish=True)
        assert saved.closed and saved.remaining(1301) == 0
        with pytest.raises(PaperError):
            papers.change(saved, 1302, answer="late")
        papers.start("B", prepare(ITEMS, 2), 1303)
    finally:
        reopened.close()
