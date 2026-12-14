from pathlib import Path

import pytest

from aerostudy.core import paths
from aerostudy.core.errors import PathError
from aerostudy.core.paths import AppPaths


def test_override_env_is_used(isolated_data_dir: Path) -> None:
    assert paths.default_data_dir() == isolated_data_dir


def test_appdata_default_when_no_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(paths.DATA_DIR_ENV, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert paths.default_data_dir() == tmp_path / "Roaming" / "AeroStudy"


def test_blank_override_is_ignored(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(paths.DATA_DIR_ENV, "   ")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.default_data_dir() == tmp_path / "AeroStudy"


def test_venv_dir_in_localappdata(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.venv_dir() == tmp_path / "AeroStudy" / "venv"


def test_ensure_dirs_with_spaces_and_accents(tmp_path: Path) -> None:
    app_paths = AppPaths(tmp_path / "Mes données d'étude" / "AeroStudy")
    app_paths.ensure_dirs()
    for folder in app_paths.all_dirs():
        assert folder.is_dir()
    assert app_paths.crash_log.parent == app_paths.logs_dir
    assert app_paths.config_file.parent == app_paths.data_dir


def test_ensure_dirs_is_idempotent(isolated_data_dir: Path) -> None:
    app_paths = AppPaths.from_environment()
    app_paths.ensure_dirs()
    app_paths.ensure_dirs()
    assert app_paths.logs_dir.is_dir()


def test_ensure_dirs_reports_clear_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file-not-folder"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(PathError) as info:
        AppPaths(blocker / "AeroStudy").ensure_dirs()
    assert info.value.message_key == "error.paths"
    assert "path" in info.value.params
