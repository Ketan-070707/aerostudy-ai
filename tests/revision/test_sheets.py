from pathlib import Path

import pytest

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.revision.sheets import KINDS, Sheets, Source, compose, outline

SAMPLE = Source(
    "CM v1 · Page 2",
    "Traction",
    "Définition : la contrainte est une force par surface.\n$P=F/S$\n"
    "Méthode : diviser la force par la surface.\n"
    "Attention aux erreurs de signe.\n2 kN\n12 * 3 = 9",
)


@pytest.mark.parametrize("kind", KINDS)
def test_modes(kind: str) -> None:
    text = compose(kind, [SAMPLE], "Force", "Source")
    assert "CM v1 · Page 2" in text
    if kind == "examples":
        assert "36" in text and "= 9" not in text
    if kind == "conversions":
        assert "2000 N" in text
    if kind == "table":
        assert "| ---" in text
    if kind == "formulas":
        assert "$P=F/S$" in text and "Définition" not in text


def test_missing_and_untrusted() -> None:
    assert not compose("examples", [Source("A", "B", "a=1\nexec(5)\n2/0")], "A", "B")
    assert not compose("errors", [Source("A", "B", "2+3")], "A", "B")
    assert not compose("conversions", [Source("A", "B", "-4 unknown")], "A", "B")


def test_map() -> None:
    assert outline("# A\n## B\n### C\n## D\ntext") == [(-1, "A"), (0, "B"), (1, "C"), (0, "D")]


def test_storage(tmp_path: Path) -> None:
    db = Database(tmp_path / "s.db")
    try:
        migrate.upgrade(db.engine, "0009")
        with db.engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO flash_decks VALUES(1,'A','B')")
        migrate.upgrade(db.engine)
        store = Sheets(db)
        first = store.save(None, "A", "# Course")
        store.save(None, "A", "# Other")
        store.save(first, "B", "# Course\n## Page 1")
        assert len(store.listing()) == 2
        assert Sheets(db).read(first) == "# Course\n## Page 1"
        with db.engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT chapter FROM flash_decks").scalar() == "B"
    finally:
        db.close()
