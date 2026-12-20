import json
from datetime import date
from pathlib import Path

import pytest

from aerostudy.grades.book import Book, Entry, Store, progress, required
from aerostudy.grades.imports import convert, read_sheet
from aerostudy.grades.rules import GradeError, ipsa_s1

DAY = date(2026, 12, 19)
FIRST = Entry("Calcul différentiel", "Partiel", 12, DAY, "Ma211")
SECOND = Entry("DS", "Devoir sur table", 15, DAY, "Ma211", "future")


def test_simulation_and_absences() -> None:
    book = Book(
        ipsa_s1(),
        [
            FIRST,
            SECOND,
            Entry("A", "TP", None, DAY, "Ma211", "excused"),
            Entry("B", "TP", None, DAY, "Ma211", "absent"),
        ],
    )
    assert book.report().mean == 12
    assert book.report(True).mean == 13.2
    assert book.absences == (1, 1)
    assert progress(book, "Ma211") == [(1, 12)]
    assert required(book, "Ma211", "TP", 14, "subject") == 18
    assert required(book, "Ma211", "TP", 20, "general") is None
    assert required(book, "Ma211", "TP", 1, "unit") == 0
    assert Book.decode(book.encode()) == book
    assert book.report().mean == 12


def test_minimum_and_unreachable() -> None:
    book = Book(ipsa_s1(), [FIRST])
    assert required(book, "Ma211", "Devoir sur table", 13.201, "subject") == 15.01
    with pytest.raises(GradeError):
        required(book, "Sh212", "TP", 10, "general")


def test_persistence(tmp_path: Path) -> None:
    path = tmp_path / "grades.json"
    store = Store(path)
    book = store.load()
    other = Store(path)
    other.load()
    store.save(book)
    with pytest.raises(GradeError):
        other.save(book)
    store.save(Book(book.rules, [FIRST]))
    assert Store(path).load().entries == [FIRST]
    assert Book.decode(store.backup.read_text(encoding="utf8")) == book
    path.write_text("bad")
    with pytest.raises(GradeError):
        Store(path).load()
    assert path.read_text() == "bad"


@pytest.mark.parametrize("ext", ["csv", "xlsx", "json"])
def test_mapping(tmp_path: Path, ext: str) -> None:
    path = tmp_path / ("marks." + ext)
    rows = [
        ["score", "title", "kind", "day", "state"],
        ["12,5", "Ma211", "Partiel", "19/12/2026", ""],
        ["", "Unknown", "DS", "", "absent"],
    ]
    if ext == "csv":
        path.write_text("\n".join(";".join(row) for row in rows), encoding="utf-8-sig")
    elif ext == "xlsx":
        from openpyxl import Workbook

        wb = Workbook()
        assert wb.active is not None
        for row in rows:
            wb.active.append(row)
        wb.save(path)
    else:
        path.write_text(
            json.dumps({"notes": [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]})
        )
    sheet = read_sheet(path)
    items = convert(sheet, [1, 2, 0, 3, 4], ipsa_s1())
    assert items[0].score == 12.5 and items[0].day == DAY
    assert items[0].subject == "Ma211"
    assert items[1].status == "absent" and items[1].score is None
    assert Book(ipsa_s1(), items).report().assignments == ("Ma211", None)


@pytest.mark.parametrize("score", ["21", "=-1", "NaN", "-0.1"])
def test_invalid_row(tmp_path: Path, score: str) -> None:
    path = tmp_path / "x.csv"
    path.write_text("code;note\nMa211;12\nMa211;" + score)
    with pytest.raises(GradeError) as error:
        convert(read_sheet(path), [0, None, 1, None, None], ipsa_s1())
    assert error.value.params["row"] == 3


def test_reject_formulas(tmp_path: Path) -> None:
    from openpyxl import Workbook

    path = tmp_path / "formula.xlsx"
    workbook = Workbook()
    assert workbook.active is not None
    workbook.active.append(["code", "note"])
    workbook.active.append(["Ma211", "=12+1"])
    workbook.save(path)
    with pytest.raises(GradeError) as error:
        read_sheet(path)
    assert error.value.message_key == "grades.formula"


def test_history_and_missing() -> None:
    late = Entry("DS", "Devoir sur table", 15, DAY, "Ma211")
    early = Entry("TP", "TP", 9, date(2026, 1, 1), "Ma211")
    missing = Entry("TP", "TP", None, None, "Ma211")
    book = Book(ipsa_s1(), [late, early, missing, SECOND])
    assert progress(book, "Ma211") == [(1, 9), (2, 13)]
    assert book.report().mean == 13
    assert book.absences == (0, 0)


def test_failed_write_preserves_previous(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "grades.json"
    store = Store(path)
    book = Book(ipsa_s1(), [FIRST])
    store.save(book)

    def fail(_fd: int) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("aerostudy.grades.book.os.fsync", fail)
    with pytest.raises(OSError):
        store.save(Book(ipsa_s1(), []))
    assert Store(path).load() == book
