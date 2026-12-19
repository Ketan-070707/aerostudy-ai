"""Windows entry point with a separate, temporary-profile packaging check."""

from __future__ import annotations

import math
import os
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from datetime import UTC
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from aerostudy.ui.context import UiContext


def _check_upgrade(root: Path) -> None:
    """Exercise the migration scripts and inspect the backup inside the frozen build."""
    from aerostudy.database import migrate
    from aerostudy.database.engine import Database
    from aerostudy.database.service import DatabaseService
    from aerostudy.revision.sheets import Sheets

    path = root / "previous.db"
    previous = Database(path)
    marker = "Révision fictive"
    try:
        migrate.upgrade(previous.engine, "0012")
        key = Sheets(previous).save(None, "Essai", marker)
    finally:
        previous.close()
    service = DatabaseService(path, root / "previous-backups")
    try:
        current = service.open()
        assert migrate.current_revision(current.engine) == migrate.head_revision()
        assert Sheets(current).read(key) == marker
        backup = service.last_migration_backup
        assert backup and backup.path.is_file()
        snapshot = Database(backup.path)
        try:
            assert migrate.current_revision(snapshot.engine) == "0012"
            assert Sheets(snapshot).read(key) == marker
        finally:
            snapshot.close()
    finally:
        service.close()


def _check_windows_plugins(app: QApplication) -> None:
    """Check text input, speech discovery and media startup without using a device."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtMultimedia import QMediaPlayer
    from PySide6.QtTextToSpeech import QTextToSpeech
    from PySide6.QtWidgets import QLineEdit

    field = QLineEdit()
    event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_E, Qt.KeyboardModifier.NoModifier, "é")
    app.sendEvent(field, event)
    assert field.text() == "é"
    assert {"winrt", "sapi"}.intersection(QTextToSpeech.availableEngines())
    assert QMediaPlayer().isAvailable()


def _check_calendar() -> None:
    from aerostudy.revision.ics import busy_intervals
    from aerostudy.ui.calendar_zone import CalendarZones

    for name in ("Europe/Paris", "Romance Standard Time"):
        data = (
            f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nDTSTART;TZID={name}:20260322T090000\n"
            "DURATION:PT1H\nRRULE:FREQ=WEEKLY;COUNT=2\nEND:VEVENT\nEND:VCALENDAR"
        )
        events = busy_intervals(data.encode(), local=UTC, zones=CalendarZones())
        assert [event.start.hour for event in events] == [8, 7]


def _wait_for(app: QApplication, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 20
    while not done():
        if time.monotonic() >= deadline:
            raise TimeoutError("Formula rendering did not complete")
        app.processEvents()
        time.sleep(0.01)


def _check_science(app: QApplication, ctx: UiContext, root: Path) -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtWebEngineWidgets import QWebEngineView

    from aerostudy.mathematics.tools import compute
    from aerostudy.ui.math_view import MathViewLike, make_math_view
    from aerostudy.ui.science import SciencePlot

    assert compute("minimum", "x^3-2x", "0", "2").exact == "(sqrt(6)/3, -4*sqrt(6)/9)"
    spline = compute("spline", "0;1;2", "0;1;0", "1/2")
    assert spline.approximate is not None and math.isclose(spline.approximate, 11 / 16)
    plot = SciencePlot(ctx.theme, "x", "y")
    try:
        xs, ys = zip(*spline.trajectory, strict=True)
        plot.set_series(xs, ys)
        plot.show()
        app.processEvents()
        plot.export_png(root / "courbe.png")
        plot.export_csv(root / "courbe.csv")
        assert not QImage(str(root / "courbe.png")).isNull()
        assert len((root / "courbe.csv").read_text().splitlines()) == len(xs) + 1
    finally:
        plot.close()

    widget = make_math_view()
    try:
        assert isinstance(widget, QWebEngineView)
        widget.show()
        view = cast("MathViewLike", widget)
        view.show_answer(r"$$\frac{1}{2}$$", ctx.theme.tokens)
        _wait_for(app, lambda: view.rendered)
        result: list[object] = []
        widget.page().runJavaScript("document.querySelectorAll('.katex').length", 0, result.append)
        _wait_for(app, lambda: bool(result))
        assert result == [1]
    finally:
        widget.close()


def smoke() -> None:
    if not __debug__:
        raise RuntimeError("Self-check requires assertions")
    with tempfile.TemporaryDirectory(prefix="AeroStudy test é ") as root:
        os.environ["AEROSTUDY_DATA_DIR"] = root
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtWidgets import QApplication

        from aerostudy.ai.budget import pricing
        from aerostudy.ai.status import AiState, AiStatus
        from aerostudy.app import bootstrap, gui
        from aerostudy.database.migrate import current_revision, head_revision
        from aerostudy.ui.first_run import FirstRunWizard

        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        pricing()
        _check_windows_plugins(app)
        _check_upgrade(Path(root))
        _check_calendar()
        services = bootstrap.start()
        try:
            assert current_revision(services.database.db.engine) == head_revision()

            def skip_onboarding() -> None:
                dialog = app.activeModalWidget()
                if isinstance(dialog, FirstRunWizard):
                    dialog.later_button.click()

            assert not services.config.settings.general.first_run_done
            QTimer.singleShot(0, skip_onboarding)
            ctx, window = gui.start_interface(app, services, lambda: AiStatus(AiState.UNAVAILABLE))
            try:
                assert services.config.settings.general.first_run_done
                for screen in window.screens:
                    window.show_screen(screen)
                    app.processEvents()
                    assert window.current_screen == screen
                assert window.noor.api is None
                _check_science(app, ctx, Path(root))
            finally:
                window.close()
                ctx.ai.stop()
                ctx.events.close()
        finally:
            services.shutdown()


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        with Path("AeroStudy-check.txt").open("x", encoding="utf-8") as report:
            try:
                smoke()
            except Exception:  # noqa: BLE001 - record startup failures without a GUI dialog
                traceback.print_exc(file=report)
                sys.exit(1)
            report.write("OK")
    else:
        from aerostudy.app.gui import main

        sys.exit(main())
