"""Fixtures for interface tests: real services in a temporary data folder, fake Ollama."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.app import bootstrap
from aerostudy.app.bootstrap import Services
from aerostudy.app.gui import build_ui
from aerostudy.ui.context import UiContext
from aerostudy.ui.main_window import MainWindow


@dataclass
class FakeOllama:
    """Stands in for the real check: tests never call a real Ollama."""

    status: AiStatus = field(default_factory=lambda: AiStatus(AiState.ACTIVE, ("qwen3:8b",)))
    calls: int = 0

    def __call__(self) -> AiStatus:
        self.calls += 1
        return self.status


@dataclass
class Ui:
    services: Services
    ctx: UiContext
    window: MainWindow
    ollama: FakeOllama


@pytest.fixture
def fake_ollama() -> FakeOllama:
    return FakeOllama()


@pytest.fixture
def make_ui(
    qapp: QApplication, qtbot: QtBot, fake_ollama: FakeOllama
) -> Iterator[Callable[[], Ui]]:
    created: list[Ui] = []

    def make() -> Ui:
        services = bootstrap.start()
        assert services.startup_backup is not None
        services.startup_backup.wait(5)
        ctx, window = build_ui(qapp, services, fake_ollama)
        qtbot.addWidget(window)
        ui = Ui(services, ctx, window, fake_ollama)
        created.append(ui)
        return ui

    yield make
    for ui in created:
        ui.ctx.ai.stop()
        ui.ctx.events.close()
        ui.window.close()
        ui.window.deleteLater()
        ui.services.shutdown()
    # Without an event loop, deleteLater() is never processed: freed widgets would pile
    # up across tests and every style change would slow down.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.setStyleSheet("")


@pytest.fixture
def ui(make_ui: Callable[[], Ui]) -> Ui:
    return make_ui()
