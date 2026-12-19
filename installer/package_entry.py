"""Windows entry point with a separate, temporary-profile packaging check."""

import os
import sys
import tempfile
import traceback
from pathlib import Path


def smoke() -> None:
    with tempfile.TemporaryDirectory(prefix="AeroStudy test é ") as root:
        os.environ["AEROSTUDY_DATA_DIR"] = root
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from aerostudy.ai.budget import pricing
        from aerostudy.ai.status import AiState, AiStatus
        from aerostudy.app import bootstrap, gui
        from aerostudy.database.migrate import current_revision, head_revision

        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        pricing()
        services = bootstrap.start()
        try:
            assert current_revision(services.database.db.engine) == head_revision()
            ctx, window = gui.build_ui(app, services, lambda: AiStatus(AiState.UNAVAILABLE))
            window.show()
            for screen in window.screens:
                window.show_screen(screen)
                app.processEvents()
                assert window.current_screen == screen
            assert window.noor.api is None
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
