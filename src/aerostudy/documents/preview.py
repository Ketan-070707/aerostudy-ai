"""Page images for the library preview (no Qt here: the interface turns the PNG into a pixmap).

Only the stored private copy is read, never the original.
"""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingTypeStubs=false

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Final

MAX_PREVIEW_PIXELS: Final = 12_000_000  # a preview never needs more (about 3000 by 4000)
POINTS_PER_INCH: Final = 72


def pdf_page_count(path: Path) -> int:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(path)
    try:
        return len(pdf)
    finally:
        pdf.close()


def render_pdf_page_png(path: Path, index: int, width_px: int) -> bytes:
    """Page ``index`` (from 0) as a PNG about ``width_px`` wide."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(path)
    try:
        page = pdf[index]
        try:
            width_pt, height_pt = page.get_size()
            scale = max(0.1, width_px / max(1.0, width_pt))
            pixels = width_pt * height_pt * scale * scale
            if pixels > MAX_PREVIEW_PIXELS:
                scale *= (MAX_PREVIEW_PIXELS / pixels) ** 0.5
            bitmap = page.render(scale=scale)  # pyright: ignore[reportArgumentType]
            buffer = io.BytesIO()
            bitmap.to_pil().save(buffer, "PNG")
            return buffer.getvalue()
        finally:
            page.close()
    finally:
        pdf.close()


Rect = tuple[float, float, float, float]  # x0, y0, x1, y1: fractions of the page, top left


@dataclass(frozen=True)
class Selection:
    quote: str  # the text under the area ("" on a scanned page)
    rects: tuple[Rect, ...]  # one per line of text, or the area itself


def select_text(path: Path, index: int, area: Rect) -> Selection:
    """The text of page ``index`` whose characters are centred in ``area``, and one
    rectangle per line it covers. Without such text (scan, picture, empty area), the area
    itself is kept: it can still be highlighted, without a quote."""
    import pypdfium2 as pdfium

    x0, y0, x1, y1 = _ordered(area)
    pdf = pdfium.PdfDocument(path)
    try:
        page = pdf[index]
        try:
            width, height = page.get_size()
            textpage = page.get_textpage()
            try:
                left, right = x0 * width, x1 * width
                top, bottom = (1 - y0) * height, (1 - y1) * height  # PDF: origin at bottom
                # A line is taken whole in height: whether its middle is in the area, not
                # each letter's (a descender would otherwise cut words in two).
                chars = [(c, textpage.get_charbox(c)) for c in range(textpage.count_chars())]
                chars = [(c, b) for c, b in chars if b[2] > b[0] and b[3] > b[1]]  # no spaces
                inside: list[int] = []
                for line in _lines(chars):
                    low = min(b[1] for _, b in line)
                    high = max(b[3] for _, b in line)
                    if not bottom <= (low + high) / 2 <= top:
                        continue
                    for char, (c_left, _, c_right, _) in line:
                        if left <= (c_left + c_right) / 2 <= right:
                            inside.append(char)
                if not inside:
                    return Selection("", ((x0, y0, x1, y1),))
                first, last = inside[0], inside[-1]
                quote = textpage.get_text_range(first, last - first + 1)
                boxes = [textpage.get_charbox(c) for c in range(first, last + 1)]
            finally:
                textpage.close()
        finally:
            page.close()
    finally:
        pdf.close()
    return Selection(_clean(quote), _line_rects(boxes, width, height))


Box = tuple[float, float, float, float]  # left, bottom, right, top in PDF points


def _lines(chars: list[tuple[int, Box]]) -> list[list[tuple[int, Box]]]:
    """Characters grouped in lines: consecutive ones whose middles share a height band."""
    lines: list[list[tuple[int, Box]]] = []
    band = (0.0, 0.0)
    for char, box in chars:
        middle = (box[1] + box[3]) / 2
        if lines and band[0] <= middle <= band[1]:
            lines[-1].append((char, box))
            band = (min(band[0], box[1]), max(band[1], box[3]))
        else:
            lines.append([(char, box)])
            band = (box[1], box[3])
    return lines


def _ordered(area: Rect) -> Rect:
    x0, y0, x1, y1 = (min(max(v, 0.0), 1.0) for v in area)
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def _clean(quote: str) -> str:
    text = quote.replace(chr(0xFFFE), "").replace(chr(13), "")
    return " ".join(text.split())


def _line_rects(
    boxes: list[tuple[float, float, float, float]], width: float, height: float
) -> tuple[Rect, ...]:
    """Union of the character boxes, line by line, as fractions of the page."""
    lines: list[list[float]] = []  # [left, bottom, right, top]
    for left, bottom, right, top in boxes:
        if right <= left or top <= bottom:
            continue
        middle = (bottom + top) / 2
        current = lines[-1] if lines else None
        if current is not None and current[1] <= middle <= current[3]:
            current[0] = min(current[0], left)
            current[1] = min(current[1], bottom)
            current[2] = max(current[2], right)
            current[3] = max(current[3], top)
        else:
            lines.append([left, bottom, right, top])
    return tuple(
        (left / width, 1 - top / height, right / width, 1 - bottom / height)
        for left, bottom, right, top in lines
    )
