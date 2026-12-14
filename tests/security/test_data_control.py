import json
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from aerostudy.app import bootstrap
from aerostudy.core.errors import DataControlError, TaskCancelledError
from aerostudy.core.paths import AppPaths
from aerostudy.core.tasks import TaskContext
from aerostudy.security.data_control import (
    DATABASE_IN_ZIP,
    MANIFEST,
    check_deletable,
    default_archive_name,
    delete_all_data,
    export_data,
    files_to_export,
)


def test_export_contains_every_file_and_a_consistent_database(
    isolated_data_dir: Path, tmp_path: Path
) -> None:
    services = bootstrap.start()
    try:
        assert services.startup_backup is not None
        services.startup_backup.wait(5)
        paths = services.paths
        services.config.save(services.config.settings)  # settings.json exists once saved
        (paths.documents_dir / "cours é.txt").write_text("contenu", encoding="utf-8")
        (paths.exports_dir / "old.zip").write_bytes(b"old export")
        target = tmp_path / "out" / "export.zip"
        target.parent.mkdir()
        result = export_data(paths, target, services.database.snapshot)
    finally:
        services.shutdown()

    assert result.archive == target and target.is_file()
    assert not target.with_name("export.zip.part").exists()
    with zipfile.ZipFile(target) as zf:
        names = set(zf.namelist())
        manifest = json.loads(zf.read(MANIFEST))
        zf.extract(DATABASE_IN_ZIP, tmp_path / "check")
    assert {DATABASE_IN_ZIP, "settings.json", "documents/cours é.txt"} <= names
    assert any(n.startswith("backups/") for n in names)
    assert any(n.startswith("logs/") for n in names)
    assert "exports/old.zip" not in names  # earlier exports are not nested
    assert not any(n.endswith(("-wal", "-shm")) for n in names), sorted(names)
    assert set(manifest["files"]) == names - {MANIFEST}
    with closing(sqlite3.connect(tmp_path / "check" / DATABASE_IN_ZIP)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("SELECT count(*) FROM app_meta").fetchone()[0] > 0


def test_export_inside_the_data_folder_is_refused(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.ensure_dirs()
    with pytest.raises(DataControlError) as info:
        export_data(paths, paths.exports_dir / "x.zip", lambda _p: None)
    assert info.value.message_key == "error.export_inside_data"


def test_export_to_a_missing_folder_is_refused(isolated_data_dir: Path, tmp_path: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.ensure_dirs()
    with pytest.raises(DataControlError) as info:
        export_data(paths, tmp_path / "nope" / "x.zip", lambda _p: None)
    assert info.value.message_key == "error.export_folder"


def test_cancelled_export_leaves_nothing(isolated_data_dir: Path, tmp_path: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.ensure_dirs()
    (paths.config_file).write_text("{}", encoding="utf-8")

    class Cancelled:
        def check_cancelled(self) -> None:
            raise TaskCancelledError("stop")

        def report(self, fraction: float | None = None, message: str = "") -> None:
            pass

    task: TaskContext = Cancelled()  # type: ignore[assignment]
    with pytest.raises(TaskCancelledError):
        export_data(paths, tmp_path / "x.zip", lambda _p: None, task)
    assert list(tmp_path.glob("x.zip*")) == []


def test_suffix_and_name() -> None:
    assert default_archive_name().startswith("AeroStudy-export-")
    assert default_archive_name().endswith(".zip")


def test_files_to_export_skips_live_database(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.ensure_dirs()
    for name in ("aerostudy.db", "aerostudy.db-wal", "settings.json"):
        (paths.data_dir / name).write_bytes(b"x")
    assert [p.name for p in files_to_export(paths)] == ["settings.json"]


def test_delete_removes_the_whole_folder(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    assert services.startup_backup is not None
    services.startup_backup.wait(5)
    services.shutdown()  # database and log closed first
    assert delete_all_data(isolated_data_dir) == []
    assert not isolated_data_dir.exists()


def test_delete_refuses_folders_that_are_not_aerostudy(tmp_path: Path) -> None:
    other = tmp_path / "Documents"
    other.mkdir()
    (other / "thesis.docx").write_bytes(b"precious")
    with pytest.raises(DataControlError):
        delete_all_data(other)
    assert (other / "thesis.docx").exists()
    with pytest.raises(DataControlError):
        check_deletable(Path.home())
    with pytest.raises(DataControlError):
        check_deletable(tmp_path / "missing")
