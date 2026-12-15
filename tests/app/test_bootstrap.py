import sys
import threading
import time
from pathlib import Path

from aerostudy.app import bootstrap
from aerostudy.core.config import GeneralSettings, Settings
from aerostudy.core.paths import AppPaths
from aerostudy.core.tasks import TaskContext, TaskState
from tests.ai.fake_provider import FakeProvider


def test_start_and_shutdown_without_window(isolated_data_dir: Path) -> None:
    hooks_before = (sys.excepthook, threading.excepthook)
    services = bootstrap.start()
    try:
        assert services.paths.data_dir == isolated_data_dir
        for folder in services.paths.all_dirs():
            assert folder.is_dir()
        assert services.translator.language == "fr"
        assert services.notices == []
        handle = services.tasks.submit("Ping", lambda ctx: "pong")
        assert handle.result(5) == "pong"
    finally:
        assert services.shutdown()
    assert services.shutdown()  # idempotent
    assert (sys.excepthook, threading.excepthook) == hooks_before
    log = services.paths.log_file.read_text(encoding="utf-8")
    assert "starting" in log and "stopped cleanly" in log


def test_language_comes_from_settings(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    from aerostudy.core.config import ConfigStore

    ConfigStore(paths.config_file).save(Settings(general=GeneralSettings(language="en")))
    services = bootstrap.start(paths)
    try:
        assert services.translator.language == "en"
    finally:
        services.shutdown()


def test_corrupted_settings_produce_a_translated_notice(isolated_data_dir: Path) -> None:
    paths = AppPaths(isolated_data_dir)
    paths.config_file.write_text("{broken", encoding="utf-8")
    services = bootstrap.start(paths)
    try:
        assert len(services.notices) == 1
        assert "illisible" in services.notices[0]
        assert services.config.corrupted_copy is not None
        assert services.config.corrupted_copy.name in services.notices[0]
    finally:
        services.shutdown()


def test_shutdown_cancels_running_tasks(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    started = threading.Event()

    def endless(ctx: TaskContext) -> None:
        started.set()
        while True:
            ctx.check_cancelled()
            time.sleep(0.01)

    handle = services.tasks.submit("Endless", endless)
    assert started.wait(5)
    t0 = time.monotonic()
    assert services.shutdown(timeout=5)
    assert time.monotonic() - t0 < 1.0
    assert handle.state is TaskState.CANCELLED


def test_database_is_ready_and_first_backup_made(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    try:
        assert services.database.db.pragma("journal_mode") == "wal"
        assert services.database.meta()["created_with_version"]
        assert services.startup_backup is not None
        first = services.startup_backup.result(5)
        assert first is not None and first.reason == "auto"
    finally:
        assert services.shutdown()
    again = bootstrap.start()
    try:
        assert again.startup_backup is not None
        assert again.startup_backup.result(5) is None  # less than 24 h ago
    finally:
        again.shutdown()


def test_shutdown_closes_database_so_file_can_be_moved(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    assert services.startup_backup is not None
    services.startup_backup.wait(5)
    services.shutdown()
    db_file = services.paths.database_file
    moved = db_file.with_name("moved.db")
    db_file.rename(moved)  # fails on Windows if a connection were still open
    assert moved.is_file()


def test_failed_migration_stops_start_cleanly(isolated_data_dir: Path) -> None:
    from sqlalchemy import text

    from aerostudy.core.errors import DatabaseNewerError

    services = bootstrap.start()
    with services.database.db.engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    services.shutdown()
    hooks_before = (sys.excepthook, threading.excepthook)
    try:
        bootstrap.start()
    except DatabaseNewerError as exc:
        assert exc.message_key == "error.database_newer"
    else:
        raise AssertionError("start() should refuse a newer database")
    assert (sys.excepthook, threading.excepthook) == hooks_before


def test_interrupted_import_is_resumed_at_start(isolated_data_dir: Path, tmp_path: Path) -> None:
    course = tmp_path / "cours.md"
    course.write_text("# Statique\n\nΣF = 0", encoding="utf-8")
    services = bootstrap.start()
    try:
        services.library._enqueue([course])  # pyright: ignore[reportPrivateUsage]
        assert services.resumed_import is None  # nothing was waiting at this start
    finally:
        services.shutdown()

    services = bootstrap.start()  # next start: the queued file is imported
    try:
        assert services.resumed_import is not None
        handle, report = services.resumed_import
        assert handle.wait(30)
        assert report.total == 1 and [d.original_name for d in services.library.documents()] == [
            "cours.md"
        ]
        assert services.library.pending_imports() == []
    finally:
        services.shutdown()


def test_shutdown_stops_answers_then_frees_ai_memory(isolated_data_dir: Path) -> None:
    services = bootstrap.start()
    fake = FakeProvider(loaded_models=["qwen3.5:4b"])
    services.ollama = fake
    services.shutdown()
    assert fake.stopped and fake.released == 1 and fake.loaded_models == []
