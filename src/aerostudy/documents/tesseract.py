"""Find Tesseract OCR on this computer (it is installed separately by the user, phase 2).

Only looks for the program: nothing is downloaded, installed or run here.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Final

TESSERACT_EXE: Final = "tesseract.exe"


def default_locations() -> list[Path]:
    """Usual install folders of the Windows installer (per machine, then per user)."""
    locations: list[Path] = []
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(variable)
        if base:
            locations.append(Path(base) / "Tesseract-OCR" / TESSERACT_EXE)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        locations.append(Path(local) / "Programs" / "Tesseract-OCR" / TESSERACT_EXE)
    return locations


def find_tesseract(extra: list[Path] | None = None) -> Path | None:
    """Path of ``tesseract.exe`` found on the PATH or in a usual folder, else ``None``."""
    on_path = shutil.which("tesseract")
    if on_path:
        return Path(on_path)
    for candidate in [*(extra or []), *default_locations()]:
        if candidate.is_file():
            return candidate
    return None
