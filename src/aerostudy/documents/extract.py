# python-docx, python-pptx and openpyxl ship without complete type information.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingTypeStubs=false
"""Text extraction by reference unit (docs/SPEC.md §8.3).

One unit per PDF page, slide, sheet, Word section (a heading and what follows it) or text
file, so that every passage later knows where it comes from. Pictures and scanned PDF pages
have no text here: they are marked for OCR (lot 2-B2).

The content is data, never instructions: nothing extracted here is interpreted or run.
Readers are imported on demand (CLAUDE.md: no heavy import at start-up).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from aerostudy.core.errors import DocumentRejectedError, TaskCancelledError
from aerostudy.documents.checks import FileKind

_log = logging.getLogger(__name__)

MAX_SHEET_CELLS: Final = 200_000  # beyond this a sheet is truncated (and the log says so)
MIN_PAGE_CHARS: Final = 20  # a PDF with less text than this per page is a scan
REF_MAX_LEN: Final = 300


class UnitKind(StrEnum):
    PAGE = "page"
    SLIDE = "slide"
    SHEET = "sheet"
    SECTION = "section"
    FILE = "file"


@dataclass(frozen=True)
class Unit:
    kind: UnitKind
    ref: str  # page or slide number, sheet name, heading text ("" before the first heading)
    text: str


@dataclass(frozen=True)
class Extraction:
    units: tuple[Unit, ...]
    needs_ocr: bool = False  # picture or scanned PDF: the text will come from OCR


Cancelled = Callable[[], bool]


def _never() -> bool:
    return False


def clean_text(text: str) -> str:
    """Unify line breaks and remove the control characters left by some readers."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("￾", "-")  # PDFium: hyphen at the end of a line
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    return re.sub(r"[ \t]+\n", "\n", text).strip()


def _check(cancelled: Cancelled) -> None:
    if cancelled():
        raise TaskCancelledError("extraction cancelled")


def extract(path: Path, kind: FileKind, cancelled: Cancelled = _never) -> Extraction:
    """Extract the units of a file already accepted by :func:`checks.check_file`."""
    readers: dict[FileKind, Callable[[Path, Cancelled], Extraction]] = {
        FileKind.PDF: _pdf,
        FileKind.DOCX: _docx,
        FileKind.PPTX: _pptx,
        FileKind.XLSX: _xlsx,
        FileKind.TEXT: _text,
        FileKind.MARKDOWN: _text,
        FileKind.PNG: _picture,
        FileKind.JPEG: _picture,
    }
    try:
        return readers[kind](path, cancelled)
    except (DocumentRejectedError, TaskCancelledError):
        raise
    except Exception as exc:
        _log.warning("Cannot extract %s (%s): %s", path.name, kind, exc)
        raise DocumentRejectedError(
            f"{path.name}: {exc}", message_key="import.rejected.unreadable", name=path.name
        ) from exc


def _pdf(path: Path, cancelled: Cancelled) -> Extraction:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as exc:
        key = "import.rejected.encrypted" if "password" in str(exc).lower() else None
        raise DocumentRejectedError(
            f"{path.name}: {exc}",
            message_key=key or "import.rejected.unreadable",
            name=path.name,
        ) from exc
    try:
        units: list[Unit] = []
        for index in range(len(pdf)):
            _check(cancelled)
            page = pdf[index]
            textpage = page.get_textpage()
            try:
                text = clean_text(textpage.get_text_range())
            finally:
                textpage.close()
                page.close()
            units.append(Unit(UnitKind.PAGE, str(index + 1), text))
    finally:
        pdf.close()
    chars = sum(len(unit.text) for unit in units)
    return Extraction(tuple(units), needs_ocr=bool(units) and chars < MIN_PAGE_CHARS * len(units))


def _is_heading(style_name: str | None) -> bool:
    name = (style_name or "").lower()
    return name.startswith(("heading", "titre")) or name == "title"


def _docx(path: Path, cancelled: Cancelled) -> Extraction:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    sections: list[tuple[str, list[str]]] = [("", [])]
    for block in document.iter_inner_content():
        _check(cancelled)
        if isinstance(block, Paragraph):
            style = block.style.name if block.style is not None else None
            if _is_heading(style) and block.text.strip():
                sections.append((block.text.strip()[:REF_MAX_LEN], []))
            else:
                sections[-1][1].append(block.text)
        elif isinstance(block, Table):  # pyright: ignore[reportUnnecessaryIsInstance]
            sections[-1][1].extend(_table_lines(block))
    units = [
        Unit(UnitKind.SECTION, heading, clean_text("\n".join(lines)))
        for heading, lines in sections
        if heading or clean_text("\n".join(lines))
    ]
    return Extraction(tuple(units))


def _table_lines(table: Any) -> Iterator[str]:
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            text = cell.text.strip()
            if not cells or cells[-1] != text:  # merged cells repeat their text
                cells.append(text)
        yield "\t".join(cells)


def _shape_lines(shapes: Any) -> Iterator[str]:
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _shape_lines(shape.shapes)
        elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            yield shape.text_frame.text
        elif getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                yield "\t".join(cell.text for cell in row.cells)


def _pptx(path: Path, cancelled: Cancelled) -> Extraction:
    from pptx import Presentation

    deck = Presentation(str(path))
    units: list[Unit] = []
    for number, slide in enumerate(deck.slides, start=1):
        _check(cancelled)
        lines = list(_shape_lines(slide.shapes))
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame
            if notes is not None and notes.text.strip():
                lines.append(notes.text)
        units.append(Unit(UnitKind.SLIDE, str(number), clean_text("\n".join(lines))))
    return Extraction(tuple(units))


def _cell_text(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _xlsx(path: Path, cancelled: Cancelled) -> Extraction:
    from openpyxl import load_workbook

    # data_only: the values Excel saved, formulas are never evaluated. A stream, because
    # openpyxl judges a path by its extension (the import works on a temporary copy).
    stream = path.open("rb")
    book = load_workbook(stream, read_only=True, data_only=True)
    units: list[Unit] = []
    try:
        for sheet in book.worksheets:
            lines: list[str] = []
            cells = 0
            for row in sheet.iter_rows(values_only=True):
                _check(cancelled)
                values = [_cell_text(v) for v in row if v is not None]
                cells += len(row)
                if values:
                    lines.append("\t".join(values))
                if cells > MAX_SHEET_CELLS:
                    _log.warning("Sheet %r of %s truncated", sheet.title, path.name)
                    break
            units.append(
                Unit(UnitKind.SHEET, str(sheet.title)[:REF_MAX_LEN], clean_text("\n".join(lines)))
            )
    finally:
        book.close()
        stream.close()
    return Extraction(tuple(units))


def decode_text(data: bytes) -> str:
    """UTF-8 (with or without BOM), else Windows-1252, the usual encoding of old notes."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _text(path: Path, cancelled: Cancelled) -> Extraction:
    _check(cancelled)
    text = clean_text(decode_text(path.read_bytes()))
    return Extraction((Unit(UnitKind.FILE, "1", text),))


def _picture(path: Path, cancelled: Cancelled) -> Extraction:
    _check(cancelled)
    from PIL import Image

    # Pillow refuses absurd pixel counts (decompression bombs) with an error.
    with Image.open(path) as image:
        image.verify()  # structure only; nothing is decoded or run
    return Extraction((Unit(UnitKind.FILE, "1", ""),), needs_ocr=True)
