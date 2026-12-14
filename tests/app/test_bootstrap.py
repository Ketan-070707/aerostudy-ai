import sys
import threading
import time
from pathlib import Path

from aerostudy.app import bootstrap
from aerostudy.core.config import GeneralSettings, Settings
from aerostudy.core.paths import AppPaths
from aerostudy.core.tasks import TaskContext, TaskState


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
