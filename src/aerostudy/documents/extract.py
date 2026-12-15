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
from collections.abc import Callable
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
MAX_TABLE_PAGES: Final = 300  # pdfplumber is slow: tables are looked for in the first pages only
# A line that opens a part of a course: "2. Bras de levier", "1.1 …", "Chapitre 3", "Exercice 2"…
HEADING_LINE: Final = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s+\S|(?:chapitre|chapter|partie|part|exercice|exercise|corrigé)\b)",
    re.IGNORECASE,
)


class UnitKind(StrEnum):
    PAGE = "page"
    SLIDE = "slide"
    SHEET = "sheet"
    SECTION = "section"
    FILE = "file"


Table = tuple[tuple[str, ...], ...]  # rows of cells


@dataclass(frozen=True)
class Unit:
    kind: UnitKind
    ref: str  # page or slide number, sheet name, heading text ("" before the first heading)
    text: str
    chapter: str | None = None  # bookmark, level-1 heading, slide title… when there is one
    tables: tuple[Table, ...] = ()  # tables found in the unit (their text is in ``text`` too)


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
    text = text.replace("\ufffe", "-")  # PDFium: hyphen at the end of a line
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
        bookmarks = _bookmarks(pdf)
        texts: list[str] = []
        for index in range(len(pdf)):
            _check(cancelled)
            page = pdf[index]
            textpage = page.get_textpage()
            try:
                texts.append(clean_text(textpage.get_text_range()))
            finally:
                textpage.close()
                page.close()
    finally:
        pdf.close()
    chars = sum(len(text) for text in texts)
    needs_ocr = bool(texts) and chars < MIN_PAGE_CHARS * len(texts)
    tables = {} if needs_ocr else _pdf_tables(path, texts, cancelled)
    units: list[Unit] = []
    chapter: str | None = None
    for index, text in enumerate(texts):
        if index in bookmarks:
            chapter = bookmarks[index]
        elif not bookmarks:
            chapter = heading_of(text) or chapter
        units.append(Unit(UnitKind.PAGE, str(index + 1), text, chapter, tables.get(index, ())))
    return Extraction(tuple(units), needs_ocr=needs_ocr)


def heading_of(text: str) -> str | None:
    """The first line of a page or file when it looks like the start of a part of the course."""
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if first.startswith("#"):
        first = first.lstrip("#").strip()
    return first[:REF_MAX_LEN] if first and HEADING_LINE.match(first) else None


def _bookmarks(pdf: Any) -> dict[int, str]:
    """Top-level bookmarks: page index → title (the last one wins on a shared page)."""
    found: dict[int, str] = {}
    try:
        for bookmark in pdf.get_toc(max_depth=1):
            destination = bookmark.get_dest()
            index = destination.get_index() if destination is not None else None
            title = (bookmark.get_title() or "").strip()
            if index is not None and title:
                found[index] = title[:REF_MAX_LEN]
    except Exception as exc:  # noqa: BLE001 - a broken outline must not block the import
        _log.warning("Unreadable PDF bookmarks: %s", exc)
    return found


def _pdf_tables(path: Path, texts: list[str], cancelled: Cancelled) -> dict[int, tuple[Table, ...]]:
    import pdfplumber

    found: dict[int, tuple[Table, ...]] = {}
    try:
        with pdfplumber.open(path) as pdf:
            for index, page in enumerate(pdf.pages[:MAX_TABLE_PAGES]):
                _check(cancelled)
                if not texts[index]:
                    continue
                # Bold text drawn twice would double every letter: dedupe first.
                raw = page.dedupe_chars().extract_tables()
                tables = tuple(_clean_table(table) for table in raw)
                tables = tuple(table for table in tables if table)
                if tables:
                    found[index] = tables
    except TaskCancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - tables are a bonus, the text is already read
        _log.warning("Tables of %s not read: %s", path.name, exc)
    return found


def _clean_table(rows: Any) -> Table:
    cleaned: list[tuple[str, ...]] = []
    for row in rows:
        cells = tuple(" ".join(str(cell or "").split()) for cell in row)
        if any(cells):
            cleaned.append(cells)
    return tuple(cleaned)


def heading_level(style_name: str | None) -> int | None:
    """0 for the document title, 1 for "Heading 1" / "Titre 1"…, None for body text."""
    name = (style_name or "").lower()
    if name == "title" or name == "titre":
        return 0
    match = re.fullmatch(r"(?:heading|titre)\s*(\d)", name)
    return int(match.group(1)) if match else None


def _docx(path: Path, cancelled: Cancelled) -> Extraction:
    from docx import Document
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    # (heading, chapter, lines, tables)
    sections: list[tuple[str, str | None, list[str], list[Table]]] = [("", None, [], [])]
    chapter: str | None = None
    for block in document.iter_inner_content():
        _check(cancelled)
        if isinstance(block, Paragraph):
            style = block.style.name if block.style is not None else None
            level = heading_level(style)
            heading = block.text.strip()[:REF_MAX_LEN]
            if level is not None and heading:
                if level == 1:
                    chapter = heading
                sections.append((heading, chapter if level >= 1 else None, [], []))
            else:
                sections[-1][2].append(block.text)
        elif isinstance(block, DocxTable):  # pyright: ignore[reportUnnecessaryIsInstance]
            rows = _docx_rows(block)
            sections[-1][2].extend("\t".join(row) for row in rows)
            sections[-1][3].append(rows)
    units = [
        Unit(UnitKind.SECTION, heading, clean_text("\n".join(lines)), chap, tuple(tables))
        for heading, chap, lines, tables in sections
        if heading or clean_text("\n".join(lines))
    ]
    return Extraction(tuple(units))


def _docx_rows(table: Any) -> Table:
    rows: list[tuple[str, ...]] = []
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            text = cell.text.strip()
            if not cells or cells[-1] != text:  # merged cells repeat their text
                cells.append(text)
        rows.append(tuple(cells))
    return tuple(rows)


def _shape_content(shapes: Any, lines: list[str], tables: list[Table]) -> None:
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            _shape_content(shape.shapes, lines, tables)
        elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            lines.append(shape.text_frame.text)
        elif getattr(shape, "has_table", False) and shape.has_table:
            rows = tuple(tuple(cell.text.strip() for cell in row.cells) for row in shape.table.rows)
            lines.extend("\t".join(row) for row in rows)
            tables.append(rows)


def _pptx(path: Path, cancelled: Cancelled) -> Extraction:
    from pptx import Presentation

    deck = Presentation(str(path))
    units: list[Unit] = []
    for number, slide in enumerate(deck.slides, start=1):
        _check(cancelled)
        lines: list[str] = []
        tables: list[Table] = []
        _shape_content(slide.shapes, lines, tables)
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame
            if notes is not None and notes.text.strip():
                lines.append(notes.text)
        title_shape = slide.shapes.title
        title = title_shape.text_frame.text.strip() if title_shape is not None else ""
        units.append(
            Unit(
                UnitKind.SLIDE,
                str(number),
                clean_text("\n".join(lines)),
                title[:REF_MAX_LEN] or None,
                tuple(tables),
            )
        )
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
    chapter = heading_of(text) if path.suffix.lower() in {".md", ".markdown"} else None
    if chapter is None and text.lstrip().startswith("# "):
        chapter = text.lstrip()[2:].splitlines()[0].strip()[:REF_MAX_LEN] or None
    return Extraction((Unit(UnitKind.FILE, "1", text, chapter),))


def _picture(path: Path, cancelled: Cancelled) -> Extraction:
    _check(cancelled)
    from PIL import Image

    # Pillow refuses absurd pixel counts (decompression bombs) with an error.
    with Image.open(path) as image:
        image.verify()  # structure only; nothing is decoded or run
    return Extraction((Unit(UnitKind.FILE, "1", ""),), needs_ocr=True)
