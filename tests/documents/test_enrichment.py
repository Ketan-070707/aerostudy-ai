"""Lot 2-B2: OCR in the import, chapters, tables, math zones, resume after closing."""

import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from aerostudy.core.tasks import TaskManager, TaskState
from aerostudy.database.service import DatabaseService
from aerostudy.documents.checks import FileKind, Limits
from aerostudy.documents.extract import extract, heading_level, heading_of
from aerostudy.documents.library import DocumentStatus, Library, Outcome
from aerostudy.documents.math_zones import ZoneKind, find_math_zones
from aerostudy.documents.ocr import OcrError, OcrResult, find_engine
from tests.documents.conftest import CORPUS


class FakeOcr:
    """Stands in for Tesseract: same answer for every image, counts its calls."""

    def __init__(self, text: str = "Diviseur de tension : Vs = Ve · R2 / (R1 + R2)") -> None:
        self.text = text
        self.calls = 0
        self.fail = False

    def read(self, image: Path, cancelled: Callable[[], bool] = lambda: False) -> OcrResult:
        assert image.is_file()
        self.calls += 1
        if self.fail:
            raise OcrError("broken")
        return OcrResult(self.text, 87.5)


def make_library(database: DatabaseService, folder: Path, engine: FakeOcr | None) -> Library:
    return Library(database.db, folder / "documents", ocr=lambda: engine)


# ---------------------------------------------------------------------- OCR in the import


def test_scans_are_read_by_ocr_during_import(database: DatabaseService, tmp_path: Path) -> None:
    engine = FakeOcr()
    library = make_library(database, tmp_path, engine)
    for name in ("scan_electronique.png", "scan_electronique.pdf"):
        result = library.import_one(CORPUS / name)
        assert result.outcome is Outcome.IMPORTED and result.document_id is not None
        [unit] = library.units(result.document_id)
        assert (unit.source, unit.ocr_confidence) == ("ocr", 87.5)
        assert "Vs = Ve" in unit.text and unit.math_zones  # formulas found in OCR text too
    assert engine.calls == 2
    assert {d.status for d in library.documents()} == {DocumentStatus.READY}
    assert not any((library.documents_dir / ".incoming").iterdir())  # rendered pages removed


def test_text_pdf_never_goes_through_ocr(database: DatabaseService, tmp_path: Path) -> None:
    engine = FakeOcr()
    library = make_library(database, tmp_path, engine)
    library.import_one(CORPUS / "cm_mecanique_solide.pdf")
    assert engine.calls == 0


def test_without_tesseract_scans_wait_then_are_read_later(
    database: DatabaseService, tmp_path: Path
) -> None:
    engine: FakeOcr | None = None
    library = Library(database.db, tmp_path / "documents", ocr=lambda: engine)
    document_id = library.import_one(CORPUS / "scan_electronique.png").document_id
    assert library.pending_ocr() == [document_id]
    assert library.run_pending_ocr() == 0  # still no engine
    engine = FakeOcr()
    engine.fail = True
    assert library.run_pending_ocr() == 0 and library.pending_ocr() == [document_id]
    engine.fail = False
    assert library.run_pending_ocr() == 1
    assert library.pending_ocr() == []
    assert library.units(document_id or 0)[0].source == "ocr"


def test_ocr_failure_keeps_the_document(database: DatabaseService, tmp_path: Path) -> None:
    engine = FakeOcr()
    engine.fail = True
    library = make_library(database, tmp_path, engine)
    result = library.import_one(CORPUS / "scan_electronique.png")
    assert result.outcome is Outcome.IMPORTED
    assert library.documents()[0].status == DocumentStatus.NEEDS_OCR


@pytest.mark.skipif(find_engine() is None, reason="Tesseract is not installed")
def test_real_tesseract_import(database: DatabaseService, tmp_path: Path) -> None:
    library = Library(database.db, tmp_path / "documents", ocr=find_engine)
    start = time.perf_counter()
    result = library.import_one(CORPUS / "scan_electronique.pdf")
    elapsed = time.perf_counter() - start
    assert result.document_id is not None
    [unit] = library.units(result.document_id)
    assert unit.source == "ocr" and unit.ocr_confidence is not None and unit.ocr_confidence > 60
    assert "3,84" in unit.text and "diviseur" in unit.text.lower()
    print(f"OCR of one scanned page: {elapsed:.1f} s, confidence {unit.ocr_confidence}")


# ---------------------------------------------------------------------- chapters and tables


def test_pdf_chapters_from_headings() -> None:
    units = extract(CORPUS / "cm_mecanique_solide.pdf", FileKind.PDF).units
    assert units[0].chapter is None  # title page
    assert units[1].chapter == "1. Moment d'une force par rapport à un point"
    assert units[5].chapter == "5. Principe fondamental de la statique"
    td = extract(CORPUS / "td_statique_corrige.pdf", FileKind.PDF).units
    assert [u.chapter for u in td] == [
        None,
        "Exercice 2 — Clé de serrage",
        "Corrigé",
        "Corrigé de l'exercice 2",
    ]


def test_pdf_table_is_read() -> None:
    page4 = extract(CORPUS / "cm_mecanique_solide.pdf", FileKind.PDF).units[3]
    [table] = page4.tables
    assert table[0] == ("Situation", "Moment par rapport à l'axe")
    assert ("Force parallèle à l'axe", "nul") in table


def test_word_chapters_and_tables() -> None:
    units = extract(CORPUS / "cours_aero_atmosphere_portance.docx", FileKind.DOCX).units
    by_ref = {u.ref: u for u in units}
    assert by_ref["1.1 Tropopause et stratosphère"].chapter.startswith("Chapitre 1")  # type: ignore[union-attr]
    chapter1 = next(u for u in units if u.ref.startswith("Chapitre 1"))
    assert chapter1.chapter == chapter1.ref and len(chapter1.tables) == 1
    table = chapter1.tables[0]
    assert table[0][0] == "Altitude (m)" and table[-1][0] == "11 000"
    assert units[0].chapter is None  # document title


def test_slide_titles_are_chapters() -> None:
    units = extract(CORPUS / "diaporama_rdm_traction.pptx", FileKind.PPTX).units
    assert all(u.chapter for u in units)
    assert units[3].chapter == "Loi de Hooke"


def test_heading_helpers() -> None:
    assert heading_of("2. Bras de levier\ntexte") == "2. Bras de levier"
    assert heading_of("# Notes\n") is None and heading_of("## 1.2 Suite") == "1.2 Suite"
    assert heading_of("Le moment est nul.") is None and heading_of("") is None
    assert heading_level("Heading 2") == 2 and heading_level("Titre 1") == 1
    assert heading_level("Title") == 0 and heading_level("Normal") is None


def test_markdown_title_is_the_chapter(library: Library) -> None:
    document_id = library.import_one(CORPUS / "notes_vecteurs.md").document_id
    [unit] = library.units(document_id or 0)
    assert unit.chapter and [z for z in unit.math_zones if z[2] == "latex"]


def test_chapters_tables_and_formulas_are_stored(library: Library) -> None:
    document_id = library.import_one(CORPUS / "cm_mecanique_solide.pdf").document_id
    units = library.units(document_id or 0)
    assert units[3].tables and units[3].tables[0][0][0] == "Situation"
    assert units[1].chapter and units[1].chapter.startswith("1. Moment")
    zones = [units[1].text[a:b] for a, b, _kind in units[1].math_zones]
    assert any("OA ∧ F" in zone for zone in zones), zones


# ---------------------------------------------------------------------- math zones


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Le moment vaut M_O(F) = OA ∧ F. Il s'exprime en N·m.", ["M_O(F) = OA ∧ F"]),
        (
            "Exemple : R = 220 ohms et I = 0,02 A donnent U = 4,4 V.",
            ["R = 220", "I = 0,02 A", "U = 4,4 V"],
        ),
        ("Dans le plan : M = F × d.", ["M = F × d"]),
        ("ΣFx = 0, ΣFy = 0 et ΣM_A = 0.", ["ΣFx = 0", "ΣFy = 0", "ΣM_A = 0"]),
        ("La date de l'examen est fixée = demain pour tout le monde.", []),
        ("Le coût = trois euros.", []),
        ("Aucune formule ici.", []),
    ],
)
def test_printed_formulas(text: str, expected: list[str]) -> None:
    zones = find_math_zones(text)
    assert [text[z.start : z.end] for z in zones] == expected
    assert all(z.kind is ZoneKind.FORMULA for z in zones)


def test_latex_zones_come_first_and_do_not_overlap() -> None:
    text = (
        r"Produit : $\vec u \wedge \vec v$ et $$\|u\| = \sqrt{x^2}$$ puis \(a = b\) et \[c = d\]."
    )
    zones = find_math_zones(text)
    assert [z.kind for z in zones] == [ZoneKind.LATEX] * 4
    assert [text[z.start : z.end] for z in zones][1] == r"$$\|u\| = \sqrt{x^2}$$"
    assert find_math_zones("Prix : 5 $ et 6 $ hier") == []  # dollars, not maths


# ---------------------------------------------------------------------- resume


def test_closing_the_app_keeps_the_queue_and_resume_finishes(
    database: DatabaseService, tmp_path: Path
) -> None:
    folder = tmp_path / "cours"
    shutil.copytree(CORPUS, folder)
    library = Library(database.db, tmp_path / "documents")
    gate = threading.Event()
    original = library.import_one
    calls = 0

    def slow(path: Path, cancelled: Callable[[], bool] = lambda: False) -> object:
        nonlocal calls
        calls += 1
        result = original(path, cancelled)
        if calls == 3:
            gate.set()
            time.sleep(0.5)
        return result

    library.import_one = slow  # type: ignore[method-assign]
    tasks = TaskManager()
    handle, _report = library.start_import(tasks, [folder], "import")
    assert gate.wait(30)
    library.close()  # the application is closing
    tasks.shutdown(wait=True, timeout=30)
    assert handle.state is TaskState.CANCELLED
    left = library.pending_imports()
    assert len(left) == 10 - 3 and all(path.parent == folder for path in left)

    # Next start: a new library on the same database finishes the work.
    (folder / left[-1].name).unlink()  # deleted in between: simply dropped
    restarted = Library(database.db, tmp_path / "documents")
    tasks = TaskManager()
    resumed = restarted.resume(tasks, "resume")
    assert resumed is not None
    handle, report = resumed
    assert handle.wait(60) and handle.state is TaskState.SUCCEEDED
    tasks.shutdown()
    assert report.total == 6 and report.count(Outcome.IMPORTED) == 6
    assert len(restarted.documents()) == 9 and restarted.pending_imports() == []
    assert restarted.resume(TaskManager(), "again") is None


def test_cancel_by_the_user_forgets_the_queue(library: Library) -> None:
    tasks = TaskManager()
    gate = threading.Event()
    original = library.import_one

    def slow(path: Path, cancelled: Callable[[], bool] = lambda: False) -> object:
        result = original(path, cancelled)
        gate.set()
        time.sleep(0.3)
        return result

    library.import_one = slow  # type: ignore[method-assign]
    handle, report = library.start_import(tasks, [CORPUS], "import")
    assert gate.wait(30)
    handle.cancel()
    handle.wait(30)
    tasks.shutdown()
    assert report.cancelled and library.pending_imports() == []


def test_reimporting_a_known_file_does_not_copy_it(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    library.import_one(CORPUS / "cm_mecanique_solide.pdf")

    def no_copy(_path: Path) -> tuple[Path, str, int]:
        raise AssertionError("a known file must not be copied again")

    monkeypatch.setattr(library, "_copy", no_copy)
    assert library.import_one(CORPUS / "cm_mecanique_solide.pdf").outcome is Outcome.DUPLICATE


# ---------------------------------------------------------------------- limits (security review)


def test_huge_picture_is_reduced_before_ocr(tmp_path: Path) -> None:
    from PIL import Image

    from aerostudy.documents.ocr import MAX_RENDER_PIXELS, downscale_for_ocr

    big = tmp_path / "grand.png"
    Image.new("RGB", (9000, 6000), "white").save(big)
    copy = downscale_for_ocr(big, tmp_path / "copie.png")
    with Image.open(copy) as image:
        assert image.mode == "L" and image.size[0] * image.size[1] <= MAX_RENDER_PIXELS
    small = tmp_path / "petit.png"
    Image.new("RGB", (300, 200), "white").save(small)
    with Image.open(downscale_for_ocr(small, tmp_path / "copie2.png")) as image:
        assert image.size == (300, 200)


def test_ocr_never_reads_the_imported_picture_itself(
    database: DatabaseService, tmp_path: Path
) -> None:
    seen: list[Path] = []

    class Spy(FakeOcr):
        def read(self, image: Path, cancelled: Callable[[], bool] = lambda: False) -> OcrResult:
            seen.append(image)
            return super().read(image, cancelled)

    library = Library(database.db, tmp_path / "documents", ocr=lambda: Spy())
    library.import_one(CORPUS / "scan_electronique.png")
    assert seen and all(path.parent.name == ".incoming" for path in seen)


@pytest.mark.parametrize("limits", [Limits(max_ocr_pages=0), Limits(ocr_budget_s=-1)])
def test_ocr_limits_give_a_partly_read_document(
    database: DatabaseService, tmp_path: Path, limits: Limits
) -> None:
    engine = FakeOcr()
    library = Library(database.db, tmp_path / "documents", limits=limits, ocr=lambda: engine)
    document_id = library.import_one(CORPUS / "scan_electronique.pdf").document_id
    assert engine.calls == 0
    assert library.documents()[0].status == DocumentStatus.OCR_PARTIAL
    assert library.units(document_id or 0)[0].text == ""
    assert library.pending_ocr() == []  # never retried automatically


def test_deferred_ocr_gives_up_after_two_failed_tries(
    database: DatabaseService, tmp_path: Path
) -> None:
    engine: FakeOcr | None = None
    library = Library(database.db, tmp_path / "documents", ocr=lambda: engine)
    document_id = library.import_one(CORPUS / "scan_electronique.png").document_id
    engine = FakeOcr()
    engine.fail = True
    library.run_pending_ocr()
    assert library.pending_ocr() == [document_id]
    library.run_pending_ocr()
    assert library.pending_ocr() == []  # may crash the OCR every time: left alone
    assert library.documents()[0].status == DocumentStatus.NEEDS_OCR


def test_cancelled_deferred_ocr_is_not_a_failed_try(
    database: DatabaseService, tmp_path: Path
) -> None:
    from aerostudy.core.errors import TaskCancelledError

    class Stopped(FakeOcr):
        def read(self, image: Path, cancelled: Callable[[], bool] = lambda: False) -> OcrResult:
            raise TaskCancelledError("closing")

    engine: FakeOcr | None = None
    library = Library(database.db, tmp_path / "documents", ocr=lambda: engine)
    document_id = library.import_one(CORPUS / "scan_electronique.png").document_id
    engine = Stopped()
    for _ in range(3):
        with pytest.raises(TaskCancelledError):
            library.run_pending_ocr()
    assert library.pending_ocr() == [document_id]


def test_file_that_stopped_the_app_is_not_retried(
    database: DatabaseService, tmp_path: Path
) -> None:
    folder = tmp_path / "cours"
    folder.mkdir()
    good = folder / "bon.md"
    good.write_text("# Bon\n", encoding="utf-8")
    poison = folder / "poison.md"
    poison.write_text("# Poison\n", encoding="utf-8")
    library = Library(database.db, tmp_path / "documents")
    library._enqueue([poison, good])  # pyright: ignore[reportPrivateUsage]
    library._mark_started(poison)  # the app "crashed" while importing it  # pyright: ignore[reportPrivateUsage]

    restarted = Library(database.db, tmp_path / "documents")
    tasks = TaskManager()
    resumed = restarted.resume(tasks, "resume")
    assert resumed is not None
    handle, report = resumed
    assert handle.wait(30)
    tasks.shutdown()
    outcomes = {r.path.name: (r.outcome, r.message_key) for r in report.results}
    assert outcomes == {
        "bon.md": (Outcome.IMPORTED, None),
        "poison.md": (Outcome.FAILED, "import.interrupted"),
    }
    assert [d.original_name for d in restarted.documents()] == ["bon.md"]
    assert restarted.pending_imports() == []


def test_oversized_picture_is_refused_before_decoding(tmp_path: Path) -> None:
    from PIL import Image

    from aerostudy.documents.ocr import MAX_PICTURE_PIXELS, OcrError, downscale_for_ocr

    huge = tmp_path / "enorme.png"
    Image.new("L", (1, 1)).save(huge)
    opened = Image.open

    def fake_open(path: Path) -> Image.Image:  # a header announcing a giant picture
        image = opened(path)
        image._size = (MAX_PICTURE_PIXELS, 2)  # pyright: ignore[reportAttributeAccessIssue, reportPrivateUsage]
        return image

    import PIL.Image

    original = PIL.Image.open
    PIL.Image.open = fake_open  # pyright: ignore[reportAttributeAccessIssue, reportPrivateUsage]
    try:
        with pytest.raises(OcrError):
            downscale_for_ocr(huge, tmp_path / "copie.png")
    finally:
        PIL.Image.open = original
    assert not (tmp_path / "copie.png").exists()


def test_large_jpeg_is_decoded_reduced(tmp_path: Path) -> None:
    from PIL import Image

    from aerostudy.documents.ocr import MAX_RENDER_PIXELS, downscale_for_ocr

    photo = tmp_path / "tableau.jpg"
    Image.new("RGB", (9000, 6000), "white").save(photo, quality=50)
    with Image.open(downscale_for_ocr(photo, tmp_path / "copie.png")) as image:
        assert image.mode == "L" and image.size[0] * image.size[1] <= MAX_RENDER_PIXELS
