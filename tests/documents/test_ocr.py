"""OCR: TSV parsing, cancellation, and a real run when Tesseract is installed.

Tests marked ``tesseract`` are skipped cleanly on a machine without it (the CI).
"""

import difflib
import json
import re
import sys
from pathlib import Path

import pytest

from aerostudy.core.errors import TaskCancelledError
from aerostudy.documents import ocr
from aerostudy.documents.ocr import OcrError, find_engine, parse_tsv, render_pdf_page
from tests.documents.conftest import CORPUS, ROOT

ENGINE = find_engine()
needs_tesseract = pytest.mark.skipif(ENGINE is None, reason="Tesseract is not installed")

TSV = "\n".join(
    [
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext",
        "1\t1\t0\t0\t0\t0\t0\t0\t100\t100\t-1\t",
        "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\tLoi",
        "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t80\td'Ohm",
        "5\t1\t1\t1\t2\t1\t0\t0\t10\t10\t70\tU=RI",
        "5\t1\t2\t1\t1\t1\t0\t0\t10\t10\t-1\t ",
        "5\t1\t2\t1\t1\t2\t0\t0\t10\t10\t50\tfin",
    ]
)


def test_parse_tsv_rebuilds_lines_and_weights_confidence() -> None:
    result = parse_tsv(TSV)
    assert result.text == "Loi d'Ohm\nU=RI\n\nfin"
    # weighted by word length: (3*90 + 5*80 + 4*70 + 3*50) / 15
    assert result.confidence == pytest.approx(73.3, abs=0.05)
    assert parse_tsv("level\n").text == "" and parse_tsv("").confidence == 0.0


def test_run_reports_failures_and_cancellation(tmp_path: Path) -> None:
    python = sys.executable
    with pytest.raises(OcrError):
        ocr._run([python, "-c", "import sys; sys.exit(3)"], lambda: False)  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(TaskCancelledError):
        ocr._run([python, "-c", "import time; time.sleep(30)"], lambda: True)  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(OcrError):
        ocr._run([python, "-c", "import time; time.sleep(30)"], lambda: False, timeout=0.3)  # pyright: ignore[reportPrivateUsage]
    assert ocr._run([python, "-c", "print('ok')"], lambda: False).strip() == "ok"  # pyright: ignore[reportPrivateUsage]


def test_render_pdf_page(tmp_path: Path) -> None:
    target = render_pdf_page(CORPUS / "scan_electronique.pdf", 0, tmp_path / "page.png")
    from PIL import Image

    with Image.open(target) as image:
        assert image.size[0] > 2000  # 300 dpi for an A4 page


def similar(expected: str, text: str) -> float:
    """Best similarity of ``expected`` with a window of ``text`` (spaces ignored)."""
    needle = re.sub(r"\s+", "", expected)
    hay = re.sub(r"\s+", "", text)
    best = 0.0
    for start in range(max(1, len(hay) - len(needle) + 1)):
        window = hay[start : start + len(needle)]
        best = max(best, difflib.SequenceMatcher(None, needle, window).ratio())
    return best


@needs_tesseract
def test_real_ocr_of_the_simulated_scan() -> None:
    assert ENGINE is not None
    result = ENGINE.read(CORPUS / "scan_electronique.png")
    assert result.confidence > 60
    questions = json.loads((ROOT / "tests/fixtures/rag_eval.json").read_text(encoding="utf-8"))
    for question in questions["questions"]:
        if not question.get("needs_ocr"):
            continue
        for expected in question["expected"]:
            # OCR misreads symbols ("·" → ":"), so the check is tolerant.
            assert similar(expected["evidence"], result.text) >= 0.75, (expected, result.text)
