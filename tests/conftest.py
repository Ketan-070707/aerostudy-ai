"""Shared pytest fixtures.

Golden rule: tests never write to the real user data folder (%APPDATA%\\AeroStudy).
Every test runs with AEROSTUDY_DATA_DIR pointing to its own temporary directory.
"""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect AeroStudy user data to a per-test temporary folder."""
    data_dir = tmp_path / "AeroStudy data é"  # spaces and accents on purpose
    data_dir.mkdir()
    monkeypatch.setenv("AEROSTUDY_DATA_DIR", str(data_dir))
    return data_dir
