# pypdfium2 ships without complete type information.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportMissingTypeStubs=false
"""Local OCR with Tesseract, for pictures and scanned PDF pages (docs/SPEC.md §8.3).

Tesseract is a separate program installed by the user (never downloaded here). It is run
directly, without a console window, with a time limit and immediate cancellation; its
word-by-word output (TSV) gives the text and a confidence from 0 to 100.

Handwriting and poor scans are read as well as possible: the confidence says how much the
text can be trusted, and the interface flags low values as approximate.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Final, Protocol

from aerostudy.core.errors import TaskCancelledError
from aerostudy.documents.tesseract import find_tesseract

_log = logging.getLogger(__name__)

PREFERRED_LANGUAGES: Final = ("fra", "eng")
TIMEOUT_S: Final = 120.0
POLL_S: Final = 0.05
LOW_CONFIDENCE: Final = 60.0  # below this, the interface calls the text approximate
PDF_RENDER_DPI: Final = 300
MAX_RENDER_PIXELS: Final = 40_000_000
# Largest picture decoded for OCR (a 64 Mpx photo is about 200 MB in RGB): photos of a
# board or a page stay far below; anything larger is refused before decoding.
MAX_PICTURE_PIXELS: Final = 64_000_000
_NO_WINDOW: Final = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


class OcrError(RuntimeError):
    """Tesseract failed on one image (logged; the document stays « to OCR »)."""


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float  # mean word confidence, 0 to 100 (0 when no word was found)


class OcrReader(Protocol):
    def read(self, image: Path, cancelled: Callable[[], bool] = ...) -> OcrResult: ...


@dataclass(frozen=True)
class OcrEngine:
    executable: Path
    languages: str  # e.g. "fra+eng"

    def read(self, image: Path, cancelled: Callable[[], bool] = lambda: False) -> OcrResult:
        output = _run(
            [str(self.executable), str(image), "stdout", "-l", self.languages, "tsv"],
            cancelled,
        )
        return parse_tsv(output)


def _run(command: list[str], cancelled: Callable[[], bool], timeout: float = TIMEOUT_S) -> str:
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        creationflags=_NO_WINDOW,
    )
    deadline = time.monotonic() + timeout
    try:
        while process.poll() is None:
            if cancelled():
                raise TaskCancelledError("OCR cancelled")
            if time.monotonic() > deadline:
                raise OcrError(f"Tesseract took more than {timeout:.0f} s")
            time.sleep(POLL_S)
        out, err = process.communicate()
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()
    if process.returncode != 0:
        raise OcrError(err.decode("utf-8", errors="replace").strip()[-500:])
    return out.decode("utf-8", errors="replace")


def parse_tsv(tsv: str) -> OcrResult:
    """Rebuild lines and paragraphs from Tesseract's TSV and average the word confidences."""
    lines: dict[tuple[int, int, int, int], list[str]] = {}
    weighted = 0.0
    letters = 0
    for row in tsv.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or cells[0] != "5":
            continue
        word = cells[11].strip()
        try:
            confidence = float(cells[10])
        except ValueError:
            continue
        if not word or confidence < 0:
            continue
        key = (int(cells[1]), int(cells[2]), int(cells[3]), int(cells[4]))
        lines.setdefault(key, []).append(word)
        weighted += confidence * len(word)
        letters += len(word)
    text_lines: list[str] = []
    previous: tuple[int, int, int] | None = None
    for (page, block, paragraph, _line), words in lines.items():
        if previous is not None and previous != (page, block, paragraph):
            text_lines.append("")  # blank line between paragraphs
        text_lines.append(" ".join(words))
        previous = (page, block, paragraph)
    confidence = round(weighted / letters, 1) if letters else 0.0
    return OcrResult("\n".join(text_lines), confidence)


def installed_languages(executable: Path) -> set[str]:
    try:
        output = _run([str(executable), "--list-langs"], lambda: False, timeout=20)
    except (OcrError, OSError) as exc:
        _log.warning("Cannot list Tesseract languages: %s", exc)
        return set()
    return {line.strip() for line in output.splitlines()[1:] if line.strip()}


@cache
def find_engine() -> OcrEngine | None:
    """Tesseract with French and English if installed, else ``None`` (OCR left for later)."""
    executable = find_tesseract()
    if executable is None:
        return None
    available = installed_languages(executable)
    languages = [lang for lang in PREFERRED_LANGUAGES if lang in available]
    if not languages:
        _log.warning("Tesseract has neither French nor English data: OCR disabled")
        return None
    return OcrEngine(executable, "+".join(languages))


def downscale_for_ocr(picture: Path, target: Path) -> Path:
    """Copy a picture as a grayscale PNG for Tesseract, reduced to MAX_RENDER_PIXELS.

    Tesseract never reads the imported file itself: a huge picture cannot make it use
    unbounded memory or time. The size is checked from the header, **before** any decoding:
    above MAX_PICTURE_PIXELS the picture is refused (OcrError). JPEG pictures are decoded
    directly at a reduced size (``draft``), so the full image never sits in memory.
    """
    from PIL import Image

    with Image.open(picture) as image:
        width, height = image.size  # header only: nothing decoded yet
        if width * height > MAX_PICTURE_PIXELS:
            raise OcrError(f"picture too large for OCR: {width}x{height} pixels")
        ratio = min(1.0, (MAX_RENDER_PIXELS / (width * height)) ** 0.5)
        size = (max(1, int(width * ratio)), max(1, int(height * ratio)))
        image.draft("L", size)  # JPEG: decode at reduced scale; no effect on other formats
        gray = image.convert("L")
    if gray.size[0] * gray.size[1] > MAX_RENDER_PIXELS:
        gray = gray.resize(size)
    gray.save(target, "PNG")
    return target


def render_pdf_page(pdf_path: Path, page_index: int, target: Path) -> Path:
    """Draw one PDF page as a PNG at 300 dpi (the resolution Tesseract expects)."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(pdf_path)
    try:
        page = pdf[page_index]
        try:
            width, height = page.get_size()  # points
            scale = PDF_RENDER_DPI / 72
            pixels = width * height * scale * scale
            if pixels > MAX_RENDER_PIXELS:  # giant page: lower the resolution, not the safety
                scale *= (MAX_RENDER_PIXELS / pixels) ** 0.5
            bitmap = page.render(scale=scale, grayscale=True)  # pyright: ignore[reportArgumentType]
            bitmap.to_pil().save(target, "PNG")
        finally:
            page.close()
    finally:
        pdf.close()
    return target
