"""Measure a fresh synthetic profile. Run from the checkout, without concurrent tests."""

import os
import tempfile
import time
from pathlib import Path


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="aerostudy-metrics-") as root:
        os.environ["AEROSTUDY_DATA_DIR"] = str(Path(root) / "desktop")
        start = time.perf_counter()
        from PySide6.QtWidgets import QApplication

        from aerostudy.ai.status import AiState, AiStatus
        from aerostudy.app import bootstrap, gui
        from aerostudy.core.diagnostics import process_memory

        app = QApplication([])
        services = bootstrap.start()
        ctx, window = gui.build_ui(app, services, lambda: AiStatus(AiState.UNAVAILABLE))
        try:
            window.show()
            app.processEvents()
            print("first_ms", round(1000 * (time.perf_counter() - start)))
            end = time.perf_counter() + 2
            while time.perf_counter() < end:
                app.processEvents()
                time.sleep(0.01)
            memory = process_memory()
            if memory:
                print("idle_MiB", round(memory.working_set_bytes / 2**20, 1))
            metrics = window.open_settings("diagnostics").diagnostics.heartbeat.metrics
            app.processEvents()
            print("pauses", metrics.stalls, "max_ms", round(metrics.peak_ms))
        finally:
            window.close()
            ctx.ai.stop()
            ctx.events.close()
            services.shutdown()

        os.environ["AEROSTUDY_DATA_DIR"] = str(Path(root) / "index")
        services = bootstrap.start()
        try:
            corpus = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "corpus"
            files = [
                corpus / name for name in ("cm_mecanique_solide.pdf", "cours_centre_gravite.pdf")
            ]
            services.library.import_files(files)
            assert len(services.library.documents()) == len(files)
            start = time.perf_counter()
            services.search.sync()
            elapsed = time.perf_counter() - start
            stats = services.search.stats()
            print("passages", stats.passages, "sync_ms", round(1000 * elapsed, 2))
            start = time.perf_counter()
            services.search.sync()
            print("unchanged_ms", round(1000 * (time.perf_counter() - start), 2))
        finally:
            services.shutdown()


if __name__ == "__main__":
    main()
