import logging
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from aerostudy.core import logs
from aerostudy.core.paths import AppPaths


@pytest.fixture
def session(isolated_data_dir: Path) -> Iterator[logs.LoggingSession]:
    s = logs.setup_logging(AppPaths(isolated_data_dir))
    yield s
    s.close()


def _flush(s: logs.LoggingSession) -> str:
    s.handler.flush()
    return s.paths.log_file.read_text(encoding="utf-8")


def test_messages_go_to_log_file(session: logs.LoggingSession) -> None:
    logging.getLogger("aerostudy.core.test").info("Bonjour, données accentuées")
    assert "Bonjour, données accentuées" in _flush(session)


@pytest.mark.parametrize(
    "secret",
    [
        "sk-proj-abcdefghijklmnop1234",
        "sk-ant-api03-ABCDEFGHIJKLMNOP",
        "Bearer abcdefghijklmnopqrstuvwxyz",
        "api_key=hunter2hunter2",
        "password: correct-horse",
    ],
)
def test_secrets_are_never_written(session: logs.LoggingSession, secret: str) -> None:
    logging.getLogger("aerostudy").warning("calling with %s", secret)
    content = _flush(session)
    assert "calling with" in content
    value = secret.split("=")[-1].split(": ")[-1].split(" ")[-1]
    assert value not in content


def test_rotation_keeps_bounded_files(session: logs.LoggingSession) -> None:
    session.handler.maxBytes = 2_000
    for i in range(200):
        logging.getLogger("aerostudy").info("line %03d %s", i, "x" * 50)
    files = sorted(session.paths.logs_dir.glob("aerostudy.log*"))
    assert 1 < len(files) <= logs.BACKUP_COUNT + 1


def test_uncaught_exception_goes_to_crash_log(session: logs.LoggingSession) -> None:
    try:
        raise RuntimeError("boom in main thread")
    except RuntimeError:
        exc_type, exc, tb = sys.exc_info()
        assert exc_type is not None and exc is not None
        sys.excepthook(exc_type, exc, tb)
    crash = session.paths.crash_log.read_text(encoding="utf-8")
    assert "[main thread]" in crash
    assert "RuntimeError: boom in main thread" in crash
    assert "boom in main thread" in _flush(session)


def test_thread_exception_goes_to_crash_log(session: logs.LoggingSession) -> None:
    def worker() -> None:
        raise ValueError("boom in worker")

    thread = threading.Thread(target=worker, name="worker-1")
    thread.start()
    thread.join()
    crash = session.paths.crash_log.read_text(encoding="utf-8")
    assert "[thread worker-1]" in crash
    assert "ValueError: boom in worker" in crash


def test_close_restores_hooks(isolated_data_dir: Path) -> None:
    before = (sys.excepthook, threading.excepthook)
    s = logs.setup_logging(AppPaths(isolated_data_dir))
    assert sys.excepthook != before[0]
    s.close()
    s.close()  # idempotent
    assert (sys.excepthook, threading.excepthook) == before


def test_qt_fatal_message_goes_to_crash_log(session: logs.LoggingSession) -> None:
    logs.log_qt_message(session.paths.crash_log, "fatal", "QPainter failure", "widget.cpp:42")
    logs.log_qt_message(session.paths.crash_log, "warning", "minor Qt warning")
    crash = session.paths.crash_log.read_text(encoding="utf-8")
    assert "[qt fatal]" in crash and "widget.cpp:42" in crash
    assert "minor Qt warning" not in crash
    assert "minor Qt warning" in _flush(session)


def test_crash_log_write_failure_does_not_raise(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    logs.append_crash(blocker / "crash.log", "test", "details")  # must not raise


def test_redact_keeps_normal_text() -> None:
    assert logs.redact("Modèle qwen3.5:4b chargé") == "Modèle qwen3.5:4b chargé"


def test_safe_url_drops_credentials_and_query() -> None:
    from aerostudy.core.logs import safe_url

    assert safe_url("http://user:pass@host:11434/api?token=abc#x") == "http://host:11434/api"
    assert safe_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    assert safe_url("http://[::1]:11434/") == "http://[::1]:11434/"
    assert safe_url("http://host:notaport") == "***"
