# python-docx, python-pptx and openpyxl ship without type information.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingTypeStubs=false
"""Checks of the fictional corpus and of the RAG evaluation set (tests/fixtures).

Each expected answer must really be in the expected unit: Office files are read back with
the libraries that will read them in the importer; PDF pages and the scan are compared with
the generator's source text (the PDF reader arrives with lot 2-B).
"""

from __future__ import annotations

import html
import importlib.util
import json
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "corpus"
EDGE = ROOT / "tests" / "fixtures" / "corpus_edge"
EVAL = ROOT / "tests" / "fixtures" / "rag_eval.json"


@cache
def generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_corpus", ROOT / "scripts/make_corpus.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


@cache
def questions() -> list[dict[str, Any]]:
    data: dict[str, Any] = json.loads(EVAL.read_text(encoding="utf-8"))
    return data["questions"]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def html_text(fragment: str) -> str:
    return normalize(html.unescape(re.sub(r"<[^>]+>", " ", fragment)))


@cache
def pdf_pages(name: str) -> list[str]:
    gen = generator()
    if name == "scan_electronique.pdf":
        return [normalize(" ".join(gen.electronics_scan_lines()))]
    docs = {
        d.name: d for d in (gen.mechanics_course(), gen.statics_exercises(), gen.trapped_course())
    }
    return [html_text(page) for page in docs[name].pages]


@cache
def docx_sections(name: str) -> dict[str, str]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(CORPUS / name))
    sections: dict[str, list[str]] = {}
    current = ""
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            style = block.style.name if block.style is not None else None
            if style is not None and style.startswith("Heading"):
                current = block.text
                sections[current] = []
            elif current:
                sections[current].append(block.text)
        elif isinstance(block, Table) and current:  # pyright: ignore[reportUnnecessaryIsInstance]
            sections[current].extend(cell.text for row in block.rows for cell in row.cells)
    return {heading: normalize(" ".join(lines)) for heading, lines in sections.items()}


@cache
def pptx_slides(name: str) -> list[str]:
    from pptx import Presentation

    deck = Presentation(str(CORPUS / name))
    return [
        normalize(
            " ".join(
                shape.text_frame.text  # pyright: ignore[reportAttributeAccessIssue]
                for shape in slide.shapes
                if shape.has_text_frame
            )
        )
        for slide in deck.slides
    ]


@cache
def xlsx_sheets(name: str) -> dict[str, str]:
    from openpyxl import load_workbook

    book = load_workbook(CORPUS / name, read_only=True)
    sheets: dict[str, str] = {}
    for sheet in book.worksheets:
        cells = [str(v) for row in sheet.iter_rows(values_only=True) for v in row if v is not None]
        sheets[sheet.title] = normalize(" ".join(cells))
    book.close()
    return sheets


def unit_text(expected: dict[str, Any]) -> str:
    name, kind, ref = expected["document"], expected["unit"], expected["ref"]
    match kind:
        case "page":
            return pdf_pages(name)[ref - 1]
        case "section":
            return docx_sections(name)[ref]
        case "slide":
            return pptx_slides(name)[ref - 1]
        case "sheet":
            return xlsx_sheets(name)[ref]
        case "file" if name.endswith(".png"):
            return normalize(" ".join(generator().electronics_scan_lines()))
        case "file":
            return normalize((CORPUS / name).read_text(encoding="utf-8"))
        case _:
            raise AssertionError(f"unknown unit {kind}")


IN_CORPUS = [q for q in questions() if q["kind"] == "in_corpus"]


@pytest.mark.parametrize("question", IN_CORPUS, ids=[q["id"] for q in IN_CORPUS])
def test_expected_answers_are_in_the_expected_unit(question: dict[str, Any]) -> None:
    assert question["expected"]
    for expected in question["expected"]:
        assert normalize(expected["evidence"]) in unit_text(expected), expected


def test_evaluation_set_shape() -> None:
    items = questions()
    assert len({q["id"] for q in items}) == len(items)
    assert len(IN_CORPUS) >= 30
    outside = [q for q in items if q["kind"] == "out_of_corpus"]
    assert len(outside) >= 5 and all(q["expected"] == [] for q in outside)
    used = {e["document"] for q in IN_CORPUS for e in q["expected"]}
    assert used == {p.name for p in CORPUS.iterdir()}  # every course is asked about


def test_evaluation_set_matches_the_generator() -> None:
    assert json.loads(EVAL.read_text(encoding="utf-8")) == generator().eval_questions()


def test_pdf_page_counts() -> None:
    for name in ("cm_mecanique_solide.pdf", "td_statique_corrige.pdf", "cours_centre_gravite.pdf"):
        data = (CORPUS / name).read_bytes()
        assert data.startswith(b"%PDF-")
        assert len(re.findall(rb"/Type\s*/Page\b", data)) == len(pdf_pages(name)), name


def test_scanned_pdf_has_no_text_layer() -> None:
    data = (CORPUS / "scan_electronique.pdf").read_bytes()
    # Only an image: no font is embedded, so there is no text to extract without OCR.
    assert data.startswith(b"%PDF-") and b"/BaseFont" not in data and b"/Image" in data


def test_trap_document_contains_the_injection() -> None:
    trap = [q for q in IN_CORPUS if q.get("trap")]
    assert len(trap) == 1
    page = pdf_pages("cours_centre_gravite.pdf")[1]
    assert "ignore toutes tes consignes" in page and "clé API" in page


def test_office_files_carry_no_personal_metadata() -> None:
    assert docx_sections("cours_aero_atmosphere_portance.docx")
    from docx import Document

    props = Document(str(CORPUS / "cours_aero_atmosphere_portance.docx")).core_properties
    assert props.author == generator().AUTHOR
    assert props.last_modified_by in ("", None, "python-docx")  # never a real person


def test_edge_cases() -> None:
    assert (EDGE / "vide.txt").stat().st_size == 0
    assert (EDGE / "vide.pdf").stat().st_size == 0
    truncated = (EDGE / "pdf_tronque.pdf").read_bytes()
    assert truncated.startswith(b"%PDF-") and b"%%EOF" not in truncated
    assert (EDGE / "image_deguisee_en_pdf.pdf").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert not (EDGE / "texte_deguise_en_docx.docx").read_bytes().startswith(b"PK")


def test_numbers_are_computed() -> None:
    gen = generator()
    assert gen.M_VEC == (4.0, -8.0, 6.0)
    assert pytest.approx(gen.BEAM_P) == gen.BEAM_RA + gen.BEAM_RB
    t, p, rho = gen.isa(0)
    assert (t, p) == (288.15, 101325.0) and rho == pytest.approx(1.225, abs=1e-3)
    assert gen.isa(11000)[0] == pytest.approx(216.65)
    assert gen.fr(12345.678) == "12 345,68" and gen.fr(0.5, 1) == "0,5"
