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


@pytest.mark.parametrize("kind", ["short", "table"])
def test_course_summary_preserves_sources_without_numbered_footers(kind: str) -> None:
    from aerostudy.documents.extract import FileKind, extract

    path = Path(__file__).parents[1] / "fixtures/corpus/cm_mecanique_solide.pdf"
    pages = extract(path, FileKind.PDF).units
    sources = [Source(f"CM v1 · Page {u.ref}", "", u.text, page=u.ref) for u in pages]
    text = compose(kind, sources, "Force", "Source")
    assert "Document fictif rédigé" not in text
    assert len(sources) == 6
    for source in sources:
        assert source.ref in text
        assert "Document fictif rédigé" in source.text
    assert compose("detail", sources, "Force", "Source").count("Document fictif rédigé") == 6


@pytest.mark.parametrize("suffix", ["Page {n} of 12", "Cours — page {n} / 12", "Page {n} sur 12"])
def test_only_the_repeated_final_line_of_distinct_pages_is_removed(suffix: str) -> None:
    def source(n: int) -> Source:
        stamp = suffix.format(n=n)
        return Source(f"CM {n}", "Chapitre", f"{stamp}\n$F=ma$\n{stamp}\n\n", page=str(n))

    pages = [source(3), source(5)]
    result = compose("short", pages, "Force", "Source")
    assert result.count("$F=ma$") == 2
    for n in (3, 5):
        assert result.count(suffix.format(n=n)) == 1
        assert f"Source · CM {n}" in result


@pytest.mark.parametrize(
    "first,second",
    [
        ("F = ma — page 1 / 2", "F = ma — page 2 / 2"),
        ("P = F / S", "P = F / S"),
        ("Voir page 1 / 2", "Voir page 2 / 2"),
        ("Annexe — page 2 / 3", "Annexe — page 3 / 3"),
        ("Cours — page 1 / 2", "Cours — page 2 / 3"),
        ("Cours — page 1 / 2", "Annexe — page 2 / 2"),
    ],
)
def test_ambiguous_endings_are_kept(first: str, second: str) -> None:
    src = [Source("A", "", "Texte\n" + first, "1"), Source("B", "", "Texte\n" + second, "2")]
    text = compose("short", src, "Force", "Source")
    assert first in text and second in text


def test_a_selection_or_a_repeated_copy_of_one_page_is_not_evidence() -> None:
    first = Source("CM 1", "", "Texte\nPage 1 / 2", page="1")
    selection = Source("CM 2", "", "Texte\nPage 2 / 2")
    result = compose("short", [first, first, selection], "Force", "Source")
    assert result.count("Page 1 / 2") == 2 and "Page 2 / 2" in result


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
