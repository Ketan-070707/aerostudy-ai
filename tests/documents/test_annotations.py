"""PDF annotations: text under an area, storage outside the PDF, notes, deletion."""

import hashlib

import pytest

from aerostudy.documents.library import Library
from aerostudy.documents.preview import Selection, select_text
from tests.documents.conftest import CORPUS

TITLE_AREA = (0.05, 0.05, 0.9, 0.12)  # the title line of the lecture's first page


def test_select_text_returns_the_quote_and_one_rect_per_line() -> None:
    selection = select_text(CORPUS / "cm_mecanique_solide.pdf", 0, TITLE_AREA)
    assert selection.quote.startswith("Mécanique du solide")
    assert len(selection.rects) == 1
    x0, y0, x1, y1 = selection.rects[0]
    assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
    assert TITLE_AREA[1] <= (y0 + y1) / 2 <= TITLE_AREA[3]


def test_select_text_spans_several_lines() -> None:
    selection = select_text(CORPUS / "cm_mecanique_solide.pdf", 0, (0.0, 0.0, 1.0, 0.5))
    assert len(selection.rects) >= 2
    tops = [r[1] for r in selection.rects]
    assert tops == sorted(tops)  # top to bottom


def test_area_without_text_is_kept_without_a_quote() -> None:
    scan = select_text(CORPUS / "scan_electronique.pdf", 0, (0.5, 0.2, 0.1, 0.1))
    assert scan == Selection("", ((0.1, 0.1, 0.5, 0.2),))  # reordered
    outside = select_text(CORPUS / "cm_mecanique_solide.pdf", 0, (-1.0, 0.97, 2.0, 0.99))
    assert outside.quote == "" and outside.rects == ((0.0, 0.97, 1.0, 0.99),)


def test_annotations_are_stored_outside_the_pdf(library: Library) -> None:
    document_id = library.import_one(CORPUS / "cm_mecanique_solide.pdf").document_id or 0
    stored = library.stored_path(document_id)
    before = hashlib.sha256(stored.read_bytes()).hexdigest()
    selection = select_text(stored, 0, TITLE_AREA)
    first = library.add_annotation(document_id, 0, selection, note="  à revoir  ")
    second = library.add_annotation(document_id, 0, Selection("", ((0.1, 0.02, 0.2, 0.03),)))
    items = library.annotations(document_id)
    assert [a.id for a in items] == [second, first]  # by position on the page
    assert items[1].note == "à revoir" and items[1].quote == selection.quote
    assert items[1].rects == selection.rects
    assert hashlib.sha256(stored.read_bytes()).hexdigest() == before

    library.update_annotation_note(first, "  formule clé ")
    assert library.annotations(document_id)[1].note == "formule clé"
    library.delete_annotation(second)
    assert [a.id for a in library.annotations(document_id)] == [first]


def test_annotation_errors(library: Library) -> None:
    pdf = library.import_one(CORPUS / "cm_mecanique_solide.pdf").document_id or 0
    note = library.import_one(CORPUS / "notes_vecteurs.md").document_id or 0
    area = Selection("", ((0.1, 0.1, 0.2, 0.2),))
    with pytest.raises(ValueError, match="PDF"):
        library.add_annotation(note, 0, area)
    with pytest.raises(ValueError, match="rectangle"):
        library.add_annotation(pdf, 0, Selection("x", ()))
    with pytest.raises(KeyError):
        library.add_annotation(999, 0, area)
    with pytest.raises(KeyError):
        library.update_annotation_note(999, "x")


def test_deleting_a_document_deletes_its_annotations(library: Library) -> None:
    document_id = library.import_one(CORPUS / "cm_mecanique_solide.pdf").document_id or 0
    library.add_annotation(document_id, 0, Selection("", ((0.1, 0.1, 0.2, 0.2),)))
    library.delete(document_id)
    assert library.annotations(document_id) == []


def test_long_notes_and_quotes_are_cut(library: Library) -> None:
    from aerostudy.documents.library import MAX_NOTE, MAX_QUOTE

    document_id = library.import_one(CORPUS / "cm_mecanique_solide.pdf").document_id or 0
    annotation = library.add_annotation(
        document_id, 0, Selection("q" * (MAX_QUOTE + 5), ((0.1, 0.1, 0.2, 0.2),)), "n" * 20_000
    )
    stored = library.annotations(document_id)[0]
    assert stored.id == annotation
    assert len(stored.quote) == MAX_QUOTE and len(stored.note) == MAX_NOTE
