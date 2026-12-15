"""Import pipeline: copy intact, fingerprint, duplicates, versions, deletion, background task."""

import hashlib
import shutil
import threading
import time
from pathlib import Path

import pytest
from sqlalchemy import func, select

from aerostudy.core.tasks import TaskManager, TaskState
from aerostudy.database.models import DocumentUnit
from aerostudy.documents.checks import Limits
from aerostudy.documents.library import (
    INCOMING,
    DocumentStatus,
    Library,
    Outcome,
    collect_files,
)
from tests.documents.conftest import CORPUS, EDGE


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_import_copies_the_original_intact(library: Library, tmp_path: Path) -> None:
    source = tmp_path / "Mon cours é.pdf"
    shutil.copyfile(CORPUS / "cm_mecanique_solide.pdf", source)
    before = (source.read_bytes(), source.stat().st_mtime_ns)

    result = library.import_one(source)

    assert result.outcome is Outcome.IMPORTED and result.document_id is not None
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before  # original untouched
    stored = library.stored_path(result.document_id)
    assert stored.parent == library.documents_dir and stored.read_bytes() == before[0]
    [info] = library.documents()
    assert info.title == "Mon cours é" and info.original_name == "Mon cours é.pdf"
    assert info.sha256 == sha(source) and stored.name == f"{info.sha256}.pdf"
    assert (info.file_kind, info.status, info.version, info.unit_count) == ("pdf", "ready", 1, 6)
    page2 = library.units(result.document_id)[1]
    assert (page2.kind, page2.ref, page2.source, page2.ocr_confidence) == (
        "page",
        "2",
        "text",
        None,
    )


def test_whole_corpus(library: Library) -> None:
    report = library.import_files([CORPUS])
    assert report.total == 10 and report.count(Outcome.IMPORTED) == 10, report.results
    status = {d.original_name: d.status for d in library.documents()}
    assert status["scan_electronique.png"] == DocumentStatus.NEEDS_OCR
    assert status["scan_electronique.pdf"] == DocumentStatus.NEEDS_OCR
    assert status["cm_mecanique_solide.pdf"] == DocumentStatus.READY


def test_edge_cases_are_reported_not_imported(library: Library) -> None:
    report = library.import_files([EDGE])
    assert report.total == 5
    assert {r.path.name: r.message_key for r in report.results} == {
        "image_deguisee_en_pdf.pdf": "import.rejected.type_mismatch",
        "pdf_tronque.pdf": "import.rejected.unreadable",
        "texte_deguise_en_docx.docx": "import.rejected.type_mismatch",
        "vide.pdf": "import.rejected.empty",
        "vide.txt": "import.rejected.empty",
    }
    assert all(r.outcome is Outcome.REJECTED for r in report.results)
    assert library.documents() == []
    assert not any(p.is_file() for p in library.documents_dir.iterdir())  # no copy left
    assert not any((library.documents_dir / INCOMING).iterdir())


def test_duplicate_is_detected(library: Library, tmp_path: Path) -> None:
    library.import_one(CORPUS / "fiche_thermo.txt")
    renamed = tmp_path / "autre nom.txt"
    shutil.copyfile(CORPUS / "fiche_thermo.txt", renamed)
    result = library.import_one(renamed)
    assert result.outcome is Outcome.DUPLICATE and result.message_key == "import.duplicate"
    assert result.params == {"name": "autre nom.txt", "title": "fiche_thermo"}
    assert len(library.documents()) == 1


def test_same_name_new_content_is_a_new_version(library: Library, tmp_path: Path) -> None:
    folder = tmp_path / "v"
    folder.mkdir()
    first = folder / "Cours.md"
    first.write_text("# Version 1\n", encoding="utf-8")
    one = library.import_one(first)
    first.write_text("# Version 2\n", encoding="utf-8")
    second = tmp_path / "cours.md"  # same name, other case (Windows does not care)
    shutil.copyfile(first, second)
    two = library.import_one(second)
    assert two.outcome is Outcome.NEW_VERSION
    latest = library.documents()[-1]
    assert latest.version == 2 and latest.previous_version_id == one.document_id
    [unit] = library.units(latest.id)
    assert (unit.kind, unit.ref, unit.text, unit.chapter) == (
        "file",
        "1",
        "# Version 2",
        "Version 2",
    )


def test_delete_removes_units_and_copy(library: Library) -> None:
    keep = library.import_one(CORPUS / "notes_vecteurs.md").document_id
    gone = library.import_one(CORPUS / "diaporama_rdm_traction.pptx").document_id
    assert keep is not None and gone is not None
    stored = library.stored_path(gone)
    library.delete(gone)
    assert not stored.exists()
    assert [d.id for d in library.documents()] == [keep]
    with library.db.session() as session:
        left = session.execute(
            select(DocumentUnit.document_id, func.count()).group_by(DocumentUnit.document_id)
        ).all()
    assert [tuple(row) for row in left] == [(keep, 1)]
    library.delete(gone)  # already gone: nothing happens


def test_deleting_a_version_keeps_the_next_one(library: Library, tmp_path: Path) -> None:
    path = tmp_path / "td.txt"
    path.write_text("v1", encoding="utf-8")
    first = library.import_one(path).document_id
    path.write_text("v2", encoding="utf-8")
    second = library.import_one(path).document_id
    assert first is not None and second is not None
    library.delete(first)
    [info] = library.documents()
    assert info.id == second and info.previous_version_id is None and info.version == 2


def test_collect_files_skips_hidden_lock_and_unknown_files(tmp_path: Path) -> None:
    root = tmp_path / "Cours S3"
    (root / "Méca" / ".cache").mkdir(parents=True)
    names = ["Méca/cm.pdf", "Méca/~$cm.docx", "Méca/.secret.txt", "Méca/.cache/x.pdf",
             "Méca/Thumbs.db", "Méca/script.exe", "Méca/vieux.doc", "notes.md"]  # fmt: skip
    for name in names:
        (root / name).write_bytes(b"x")
    found = [p.relative_to(root).as_posix() for p in collect_files([root])]
    assert found == ["notes.md", "Méca/cm.pdf", "Méca/vieux.doc"]
    explicit = root / "Méca" / "script.exe"
    assert collect_files([explicit, explicit]) == [explicit]  # given by hand: reported


def test_file_size_limit(library: Library) -> None:
    library.limits = Limits(max_file_bytes=10_000)
    result = library.import_one(CORPUS / "scan_electronique.png")
    assert result.outcome is Outcome.REJECTED and result.message_key == "import.rejected.too_large"


def test_leftovers_of_a_crash_are_cleaned(library: Library) -> None:
    incoming = library.documents_dir / INCOMING
    incoming.mkdir(parents=True, exist_ok=True)
    (incoming / "abc.part").write_bytes(b"half a file")
    (incoming / "keep.txt").write_bytes(b"not ours")
    Library(library.db, library.documents_dir)
    assert sorted(p.name for p in incoming.iterdir()) == ["keep.txt"]


def test_failure_while_saving_removes_the_copy(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object) -> tuple[int, int]:
        raise OSError("disk full")

    monkeypatch.setattr(library, "_save", broken)
    result = library.import_one(CORPUS / "fiche_thermo.txt")
    assert result.outcome is Outcome.FAILED and result.message_key == "import.failed"
    assert not any(library.documents_dir.glob("*.txt"))


def test_fifty_files_in_the_background(library: Library, tmp_path: Path) -> None:
    folder = tmp_path / "cinquante"
    folder.mkdir()
    sources = sorted(CORPUS.iterdir())
    for index in range(50):
        source = sources[index % len(sources)]
        target = folder / f"{index:02d}_{source.name}"
        if source.suffix in {".txt", ".md"}:
            target.write_text(f"{source.read_text(encoding='utf-8')}\n{index}", encoding="utf-8")
        else:
            shutil.copyfile(source, target)
    tasks = TaskManager()
    caller = threading.get_ident()
    seen: list[int] = []
    original = library.import_one

    def spy(path: Path, cancelled: object = None) -> object:
        seen.append(threading.get_ident())
        return original(path)

    library.import_one = spy  # type: ignore[method-assign]
    try:
        start = time.perf_counter()
        handle, report = library.start_import(tasks, [folder], "import")
        assert handle.wait(120)
        elapsed = time.perf_counter() - start
    finally:
        tasks.shutdown()
    assert handle.state is TaskState.SUCCEEDED, handle.error
    assert report.total == 50 and len(report.results) == 50
    assert caller not in seen  # never on the calling (interface) thread
    # identical binary copies are duplicates; edited text files are new documents
    assert report.count(Outcome.IMPORTED) + report.count(Outcome.DUPLICATE) == 50
    assert report.count(Outcome.IMPORTED) == len(library.documents())
    print(f"50 files imported in {elapsed:.1f} s")


def test_cancellation_keeps_what_is_done(library: Library) -> None:
    tasks = TaskManager()
    gate = threading.Event()
    original = library.import_one
    calls = 0

    def slow(path: Path, cancelled: object = None) -> object:
        nonlocal calls
        calls += 1
        result = original(path)
        if calls == 2:
            gate.set()
            time.sleep(0.3)
        return result

    library.import_one = slow  # type: ignore[method-assign]
    try:
        handle, report = library.start_import(tasks, [CORPUS], "import")
        assert gate.wait(30)
        handle.cancel()
        handle.wait(30)
    finally:
        tasks.shutdown()
    assert handle.state is TaskState.CANCELLED
    assert report.cancelled and len(report.results) == 2 < report.total
    assert len(library.documents()) == 2


def test_file_swapped_after_the_check_is_refused(
    library: Library, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The private copy is checked too: a file replaced between check and copy is refused."""
    source = tmp_path / "cours.pdf"
    shutil.copyfile(CORPUS / "cm_mecanique_solide.pdf", source)
    real_copy = library._copy  # pyright: ignore[reportPrivateUsage]

    def swap_then_copy(path: Path) -> tuple[Path, str, int]:
        path.write_bytes((CORPUS / "scan_electronique.png").read_bytes())  # no longer a PDF
        return real_copy(path)

    monkeypatch.setattr(library, "_copy", swap_then_copy)
    result = library.import_one(source)
    assert result.outcome is Outcome.REJECTED
    assert result.message_key == "import.rejected.type_mismatch"
    assert result.params["name"] == "cours.pdf"
    assert library.documents() == []
    assert not any(p.is_file() for p in library.documents_dir.iterdir())
