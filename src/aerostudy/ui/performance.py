"""Lightweight session measurements. No prompts, paths or model replies are retained."""

import logging
from dataclasses import dataclass
from time import perf_counter

from PySide6.QtCore import QObject, Qt, QTimer

from aerostudy.ai.providers.base import Usage

_log = logging.getLogger(__name__)


@dataclass
class SessionMetrics:
    stalls: int = 0
    peak_ms: float = 0
    first_sum: float = 0
    first_count: int = 0
    total_sum: float = 0
    total_count: int = 0

    def observe_gap(self, ms: float) -> None:
        if ms > 100:
            self.stalls += 1
            self.peak_ms = max(self.peak_ms, ms)
            _log.warning("UI heartbeat gap %.1f ms", ms)

    def answer(self, usage: Usage) -> None:
        if usage.first_token_s is not None and usage.first_token_s >= 0:
            self.first_sum += usage.first_token_s
            self.first_count += 1
        if usage.total_s > 0:
            self.total_sum += usage.total_s
            self.total_count += 1


class Heartbeat(QObject):
    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.metrics = SessionMetrics()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.last = perf_counter()
        self.timer.start(20)

    def tick(self) -> None:
        now = perf_counter()
        self.metrics.observe_gap((now - self.last) * 1000)
        self.last = now
