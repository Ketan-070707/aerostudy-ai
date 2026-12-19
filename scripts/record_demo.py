"""Record the actual library-to-sheet workflow on a temporary, offline profile."""

from __future__ import annotations

import os
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from aerostudy.ai.embeddings import Embedder, EmbeddingError
from aerostudy.ai.status import AiState, AiStatus
from aerostudy.app import bootstrap, gui
from aerostudy.core.config import AiSettings
from aerostudy.ui.screens.library import LibraryScreen
from aerostudy.ui.screens.sheets import SheetsScreen

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT / "tests/fixtures/corpus/cm_mecanique_solide.pdf"


def offline(_: AiSettings) -> Embedder:
    raise EmbeddingError("No online services in demo", message_key="search.semantic.no_model")


def record(app: QApplication, output: Path) -> None:
    def wait(done: Callable[[], bool], timeout: float = 30) -> None:
        end = time.monotonic() + timeout
        while not done():
            if time.monotonic() >= end:
                raise TimeoutError("Demo action did not finish")
            app.processEvents()
            time.sleep(0.01)

    paths: list[Path] = []
    durations: list[int] = []

    def frame(name: str, duration: int) -> None:
        settle = time.monotonic() + 0.6
        wait(lambda: time.monotonic() >= settle)
        path = output / f"{len(paths)}-{name}.png"
        if not window.grab().save(str(path)):
            raise OSError("Could not save frame")
        paths.append(path)
        durations.append(duration)

    services = bootstrap.start()
    try:
        ctx, window = gui.build_ui(app, services, lambda: AiStatus(AiState.UNAVAILABLE), offline)
        ctx.theme.reduce_animations = True
        ctx.theme.apply("light")
        ctx.ai.start()
        window.resize(1280, 800)
        window.show()
        try:
            window.show_screen("library")
            library = window.screens["library"]
            assert isinstance(library, LibraryScreen)
            frame("library", 1500)
            library.start_import([COURSE])
            wait(lambda: not library.importing and ctx.search.index.stats().passages > 0)
            (doc,) = services.library.documents()
            assert library.select_document(doc.id)
            frame("course", 2600)
            window.show_screen("sheets")
            sheet = window.screens["sheets"]
            assert isinstance(sheet, SheetsScreen)
            wait(sheet.generate.isEnabled)
            frame("choose", 1800)
            sheet.generate.click()
            wait(lambda: sheet.task is None)
            generated = sheet.editor.toPlainText()
            assert "Document fictif rédigé" not in generated
            assert all(f"Page {n}" in generated for n in range(1, 7))
            frame("preview", 2400)
            # Demonstrate reviewing this particular fixture in the editor before saving.
            blocks = generated.split("\n\n")
            blocks[0] = "# Mécanique du solide"
            blocks[1] = "## Prérequis"
            sheet.editor.setPlainText("\n\n".join(blocks))
            assert "Page 2" in sheet.editor.toPlainText()
            frame("reviewed", 2900)
            sheet.save.click()
            assert len(sheet.store.listing()) == 1
            sheet.tabs.setCurrentIndex(1)
            wait(lambda: len(sheet.scene.items()) >= 3)
            frame("map", 3000)
        finally:
            window.close()
            ctx.ai.stop()
            ctx.events.close()
    finally:
        services.shutdown()

    frames: list[Image.Image] = []
    for path in paths:
        with Image.open(path) as image:
            frames.append(image.copy())
    frames[0].save(
        output / "revision.gif",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
    )


if __name__ == "__main__":
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    parent = ROOT / "screenshots"
    parent.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="demo-", dir=parent))
    print(output)
    with tempfile.TemporaryDirectory(prefix="AeroStudy demo ") as root:
        os.environ["AEROSTUDY_DATA_DIR"] = root
        record(QApplication([]), output)
