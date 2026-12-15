"""Shared pytest fixtures.

Golden rule: tests never write to the real user data folder (%APPDATA%\\AeroStudy).
Every test runs with AEROSTUDY_DATA_DIR pointing to its own temporary directory.
"""

import os
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, Qt

# Qt tests never open real windows; set before any QApplication exists. The virtual screen is
# 2560x1440 (Qt's offscreen default is 800x800, smaller than the window's minimum size).
_SCREEN_CONFIG = Path(__file__).resolve().parent / "ui" / "offscreen.json"
if os.environ.get("QT_QPA_PLATFORM", "offscreen") == "offscreen":
    # Qt splits the platform arguments on ":", so "C:" in an absolute path would break it:
    # pass a relative path instead (or keep the default screen if that is impossible).
    try:
        _relative = Path(os.path.relpath(_SCREEN_CONFIG)).as_posix()
        os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={_relative}"
    except ValueError:  # config on another drive than the working directory
        os.environ["QT_QPA_PLATFORM"] = "offscreen"


# Like the application: the formula view (QtWebEngine) needs this before any QApplication.
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect AeroStudy user data to a per-test temporary folder."""
    data_dir = tmp_path / "AeroStudy data é"  # spaces and accents on purpose
    data_dir.mkdir()
    monkeypatch.setenv("AEROSTUDY_DATA_DIR", str(data_dir))
    return data_dir
