from PySide6.QtCore import qCritical, qInstallMessageHandler, qWarning
from PySide6.QtWidgets import QApplication

from aerostudy.app import bootstrap
from aerostudy.app.gui import install_qt_message_handler


def test_qt_messages_go_to_the_log(qapp: QApplication) -> None:
    services = bootstrap.start()
    try:
        install_qt_message_handler(services)
        qWarning("qt warning for the log")
        qCritical("qt critical for crash.log token=abc123")
    finally:
        qInstallMessageHandler(None)
        services.shutdown()
    log = services.paths.log_file.read_text(encoding="utf-8")
    assert "qt warning for the log" in log
    crash = services.paths.crash_log.read_text(encoding="utf-8")
    assert "qt critical for crash.log" in crash
    assert "abc123" not in log + crash  # secrets are masked
