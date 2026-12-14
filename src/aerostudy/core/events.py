"""Minimal typed publish/subscribe bus.

Handlers are called synchronously, in the publishing thread. The interface layer is
responsible for moving work to the Qt thread when a handler touches widgets. A failing
handler is logged and never prevents the other handlers from running.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

_log = logging.getLogger(__name__)

Unsubscribe = Callable[[], None]


class EventBus:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._handlers: dict[type[Any], list[Callable[[Any], None]]] = {}

    def subscribe[E](self, event_type: type[E], handler: Callable[[E], None]) -> Unsubscribe:
        """Call ``handler`` for every published event that is an instance of ``event_type``."""
        with self._lock:
            self._handlers.setdefault(event_type, []).append(handler)

        def unsubscribe() -> None:
            with self._lock:
                handlers = self._handlers.get(event_type, [])
                if handler in handlers:
                    handlers.remove(handler)

        return unsubscribe

    def publish(self, event: object) -> None:
        with self._lock:
            targets = [
                handler
                for event_type, handlers in self._handlers.items()
                if isinstance(event, event_type)
                for handler in handlers
            ]
        for handler in targets:
            try:
                handler(event)
            except Exception:  # noqa: BLE001 - one broken handler must not stop the others; logged
                _log.exception("Event handler failed for %s", type(event).__name__)

    def handler_count(self, event_type: type[Any]) -> int:
        with self._lock:
            return len(self._handlers.get(event_type, []))
