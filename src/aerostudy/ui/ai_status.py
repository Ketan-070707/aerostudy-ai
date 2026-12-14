"""Keeps the AI status badge true: checks Ollama in the background, at start and regularly."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Final

from PySide6.QtCore import QObject, QTimer, Signal

from aerostudy.ai.status import AiState, AiStatus, check_ollama
from aerostudy.core.tasks import TaskContext, TaskManager

_log = logging.getLogger(__name__)

REFRESH_MS: Final = 30_000

Checker = Callable[[], AiStatus]


class AiStatusWatcher(QObject):
    """Runs ``checker`` through the task service (never in the UI thread) and emits
    :attr:`status_changed` in the UI thread. Overlapping checks are skipped."""

    status_changed = Signal(object)  # AiStatus
    _delivered = Signal(object)  # emitted by the worker thread, received in the UI thread

    def __init__(
        self,
        tasks: TaskManager,
        checker: Checker,
        title: str,
        interval_ms: int = REFRESH_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._tasks = tasks
        self._checker = checker
        self._title = title
        self._lock = threading.Lock()
        self._running = False
        self._stopped = False
        self.status = AiStatus(AiState.CHECKING)
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.refresh)
        self._delivered.connect(self._on_status)

    def start(self) -> None:
        self._timer.start()
        self.refresh()

    def stop(self) -> None:
        self._stopped = True
        self._timer.stop()

    def refresh(self) -> bool:
        """Start a check; returns ``False`` if one is already running or the watcher stopped."""
        with self._lock:
            if self._running or self._stopped:
                return False
            self._running = True
        self._tasks.submit(self._title, self._run)
        return True

    def _run(self, _ctx: TaskContext) -> None:
        try:
            status = self._checker()
        finally:
            with self._lock:
                self._running = False
        if not self._stopped:
            # Emitted from a worker thread: Qt queues the call to the receiver's thread.
            self._delivered.emit(status)

    def _on_status(self, status: AiStatus) -> None:
        if status != self.status:
            _log.info("AI status: %s", status.state.value)
        self.status = status
        self.status_changed.emit(status)


def ollama_checker(base_url: Callable[[], str], model: Callable[[], str]) -> Checker:
    """Checker reading the URL and model from the current settings at each call."""
    return lambda: check_ollama(base_url(), model())
