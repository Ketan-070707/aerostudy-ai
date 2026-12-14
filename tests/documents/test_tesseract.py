from collections.abc import Callable
from pathlib import Path

import pytest

from aerostudy.documents import tesseract
from aerostudy.documents.tesseract import default_locations, find_tesseract


def _which(result: str | None) -> Callable[[str], str | None]:
    def which(_name: str) -> str | None:
        return result

    return which


def test_found_on_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exe = tmp_path / "tesseract.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(tesseract.shutil, "which", _which(str(exe)))
    assert find_tesseract() == exe


def test_found_in_usual_folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tesseract.shutil, "which", _which(None))
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    exe = tmp_path / "Tesseract-OCR" / "tesseract.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    assert exe in default_locations()
    assert find_tesseract() == exe


def test_absent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tesseract.shutil, "which", _which(None))
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.setenv(variable, str(tmp_path / "empty"))
    assert find_tesseract([tmp_path / "nope.exe"]) is None
