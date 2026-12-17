from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.ui.screens.sheets import SheetsScreen
from tests.revision.test_exports import TEXT
from tests.ui.conftest import Ui


@pytest.mark.parametrize("suffix", [".md", ".docx"])
def test_export(ui: Ui, qtbot: QtBot, tmp_path: Path, suffix: str) -> None:
    ui.window.show()
    ui.window.show_screen("sheets")
    screen = ui.window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    path = tmp_path / ("notes" + suffix)
    screen.editor.setPlainText(TEXT.replace("$", ""))
    screen.output.start(path)
    qtbot.waitUntil(lambda: not screen.output.busy, timeout=10000)
    assert path.stat().st_size > 30
    if suffix == ".md":
        assert path.read_text(encoding="utf8") == screen.editor.toPlainText()
    screen.output.start(path)
    qtbot.waitUntil(lambda: not screen.output.busy)
    assert screen.status.text() == ui.ctx.t("sheets.exists")


def test_pdf(ui: Ui, qtbot: QtBot, tmp_path: Path) -> None:
    import pdfplumber

    from aerostudy.ui.math_view import math_available

    if not math_available():
        pytest.skip("QtWebEngine not installed")
    ui.window.show()
    ui.window.show_screen("sheets")
    screen = ui.window.screens["sheets"]
    assert isinstance(screen, SheetsScreen)
    path = tmp_path / "notes.pdf"
    screen.output.start(path)
    assert not path.exists()
    fixture = Path(__file__).parents[1] / "fixtures" / "sheet_formulas.md"
    sheet = fixture.read_text(encoding="utf8")
    assert sheet.count("$$") == 20
    screen.editor.setPlainText(sheet)
    screen.output.start(path)
    qtbot.waitUntil(lambda: not screen.output.busy, timeout=40000)
    assert path.is_file(), screen.status.text()
    with pdfplumber.open(path) as pdf:
        assert len(pdf.pages) >= 2
        for n, page in enumerate(pdf.pages, 1):
            text = page.extract_text()
            assert "AEROSTUDY" in text and f"{n} / {len(pdf.pages)}" in text
            assert "$$" not in text
    screen.editor.setPlainText(r"$$\definitelyUnknownCommand{1}$$")
    invalid = tmp_path / "invalid.pdf"
    screen.output.start(invalid)
    qtbot.waitUntil(lambda: not screen.output.busy, timeout=40000)
    assert not invalid.exists() and screen.status.text() == ui.ctx.t("sheets.invalid_math")
