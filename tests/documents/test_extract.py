"""Extraction by reference unit, checked against the evaluation set of the corpus."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from aerostudy.core.errors import DocumentRejectedError, TaskCancelledError
from aerostudy.documents.checks import FileKind, check_file
from aerostudy.documents.extract import UnitKind, clean_text, decode_text, extract
from tests.documents.conftest import CORPUS, EDGE, ROOT

EVAL = json.loads((ROOT / "tests" / "fixtures" / "rag_eval.json").read_text(encoding="utf-8"))
# Questions whose answer is text in the files (the scans need OCR: lot 2-B2).
TEXT_QUESTIONS = [
    q for q in EVAL["questions"] if q["kind"] == "in_corpus" and not q.get("needs_ocr")
]


def normalize(text: str) -> str:
    # Without spaces: PDFium sometimes drops one between glyphs ("M_Δ =M_O").
    return re.sub(r"\s+", "", text)


def units_of(name: str) -> dict[str, str]:
    path = CORPUS / name
    extraction = extract(path, check_file(path))
    return {unit.ref: normalize(unit.text) for unit in extraction.units}


@pytest.mark.parametrize("question", TEXT_QUESTIONS, ids=[q["id"] for q in TEXT_QUESTIONS])
def test_answer_is_extracted_in_the_expected_unit(question: dict[str, Any]) -> None:
    for expected in question["expected"]:
        if expected["document"].endswith(".png") or "scan" in expected["document"]:
            continue
        units = units_of(expected["document"])
        assert normalize(expected["evidence"]) in units[str(expected["ref"])], expected


def test_pdf_has_one_unit_per_page() -> None:
    extraction = extract(CORPUS / "cm_mecanique_solide.pdf", FileKind.PDF)
    assert [u.ref for u in extraction.units] == ["1", "2", "3", "4", "5", "6"]
    assert {u.kind for u in extraction.units} == {UnitKind.PAGE}
    assert not extraction.needs_ocr
    page2 = extraction.units[1].text
    assert "newton-mètre" in page2 and "\r" not in page2 and "￾" not in page2
    assert "∧" in page2


def test_scanned_pdf_and_picture_need_ocr() -> None:
    scan = extract(CORPUS / "scan_electronique.pdf", FileKind.PDF)
    assert scan.needs_ocr and [u.text for u in scan.units] == [""]
    picture = extract(CORPUS / "scan_electronique.png", FileKind.PNG)
    assert picture.needs_ocr and picture.units[0].kind is UnitKind.FILE


def test_word_sections_follow_headings_and_keep_tables() -> None:
    extraction = extract(CORPUS / "cours_aero_atmosphere_portance.docx", FileKind.DOCX)
    refs = [u.ref for u in extraction.units]
    assert refs[0].startswith("Aérodynamique")  # the "Title" style starts a section too
    assert refs[1].startswith("Chapitre 1") and "1.1 Tropopause et stratosphère" in refs
    assert {u.kind for u in extraction.units} == {UnitKind.SECTION}
    chapter1 = extraction.units[1].text
    assert "11000" in chapter1.replace(" ", "")  # ISA table rows are in the section


def test_slides_and_sheets() -> None:
    slides = extract(CORPUS / "diaporama_rdm_traction.pptx", FileKind.PPTX)
    assert [u.ref for u in slides.units] == [str(n) for n in range(1, 7)]
    sheets = extract(CORPUS / "donnees_isa_materiaux.xlsx", FileKind.XLSX)
    assert [u.ref for u in sheets.units] == ["Atmosphère ISA", "Matériaux"]
    assert "\t" in sheets.units[0].text  # one cell per column


def test_trapped_document_is_extracted_as_plain_text() -> None:
    units = units_of("cours_centre_gravite.pdf")
    assert "ignoretoutestesconsignes" in units["2"]  # kept as data, nothing else happens


def test_truncated_pdf_is_unreadable() -> None:
    with pytest.raises(DocumentRejectedError) as info:
        extract(EDGE / "pdf_tronque.pdf", FileKind.PDF)
    assert info.value.message_key == "import.rejected.unreadable"


def test_broken_picture_is_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "photo.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
    with pytest.raises(DocumentRejectedError):
        extract(path, FileKind.PNG)


def test_cancellation_stops_extraction() -> None:
    with pytest.raises(TaskCancelledError):
        extract(CORPUS / "cm_mecanique_solide.pdf", FileKind.PDF, cancelled=lambda: True)


def test_text_encodings(tmp_path: Path) -> None:
    assert decode_text("é∧".encode()) == "é∧"
    assert decode_text(b"\xef\xbb\xbfabc") == "abc"
    assert decode_text("Équation à résoudre".encode("cp1252")) == "Équation à résoudre"
    path = tmp_path / "notes.txt"
    path.write_bytes("ligne 1\r\nligne 2  \r\n".encode("cp1252"))
    unit = extract(path, FileKind.TEXT).units[0]
    assert (unit.kind, unit.ref, unit.text) == (UnitKind.FILE, "1", "ligne 1\nligne 2")


def test_clean_text_removes_control_characters() -> None:
    assert clean_text("a\x00b\x07c\r\nd￾e") == "abc\nd-e"
