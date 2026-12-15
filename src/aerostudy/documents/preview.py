"""Page images for the library preview (no Qt here: the interface turns the PNG into a pixmap).

Only the stored private copy is read, never the original.
"""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportMissingTypeStubs=false

from __future__ import annotations

import io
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
