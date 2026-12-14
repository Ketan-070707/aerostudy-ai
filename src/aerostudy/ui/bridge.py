"""Brings events of the (thread-safe, Qt-free) event bus into the UI thread as Qt signals."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from aerostudy.core.events import EventBus
from aerostudy.core.tasks import TaskFinished


class EventBridge(QObject):
    task_finished = Signal(object)  # TaskFinished, delivered in the UI thread

    def __init__(self, bus: EventBus, parent: QObject | None = None) -> None:
        super().__init__(parent)
        # Handlers run in the publishing (worker) thread; emitting a signal from there is
        # queued by Qt to this object's thread.
        self._unsubscribe = bus.subscribe(TaskFinished, self.task_finished.emit)

    def close(self) -> None:
        self._unsubscribe()
