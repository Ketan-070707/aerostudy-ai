"""Background tasks: progress, cooperative cancellation, errors reported to the interface.

Long work (imports, indexing, generation…) never runs in the interface thread. A task is a
function receiving a :class:`TaskContext`; it reports progress and checks for cancellation.
Lifecycle events (:class:`TaskStarted`, :class:`TaskProgressed`, :class:`TaskFinished`) are
published on the :class:`~aerostudy.core.events.EventBus`, from the worker thread.
"""

from __future__ import annotations

import itertools
import logging
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from aerostudy.core.errors import AeroStudyError, TaskCancelledError, TaskError
from aerostudy.core.events import EventBus

_log = logging.getLogger(__name__)

DEFAULT_WORKERS: Final = 2


class TaskState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


FINAL_STATES: Final = frozenset({TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED})


@dataclass(frozen=True)
class TaskStarted:
    task_id: int
    title: str


@dataclass(frozen=True)
class TaskProgressed:
    task_id: int
    fraction: float | None
    message: str


@dataclass(frozen=True)
class TaskFinished:
    task_id: int
    title: str
    state: TaskState
    message_key: str | None = None
    params: tuple[tuple[str, str | int | float], ...] = ()


class TaskContext:
    """Given to the task function: progress reporting and cancellation checks."""

    def __init__(self, handle: TaskHandle[object], bus: EventBus | None) -> None:
        self._handle = handle
        self._bus = bus

    @property
    def cancelled(self) -> bool:
        return self._handle.cancel_requested

    def check_cancelled(self) -> None:
        """Raise :class:`TaskCancelledError` if cancellation was requested."""
        if self._handle.cancel_requested:
            raise TaskCancelledError(f"task {self._handle.task_id} cancelled")

    def report(self, fraction: float | None = None, message: str = "") -> None:
        """Report progress (``fraction`` between 0 and 1, or ``None`` if unknown)."""
        if fraction is not None:
            fraction = min(1.0, max(0.0, fraction))
        self._handle.set_progress(fraction, message)
        if self._bus is not None:
            self._bus.publish(TaskProgressed(self._handle.task_id, fraction, message))


class TaskHandle[T]:
    """Follow and control one submitted task (thread-safe)."""

    def __init__(self, task_id: int, title: str) -> None:
        self.task_id = task_id
        self.title = title
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._done = threading.Event()
        self._state = TaskState.PENDING
        self._fraction: float | None = None
        self._message = ""
        self._result: T | None = None
        self._error: BaseException | None = None
        self._future: Future[None] | None = None

    @property
    def state(self) -> TaskState:
        with self._lock:
            return self._state

    @property
    def progress(self) -> tuple[float | None, str]:
        with self._lock:
            return self._fraction, self._message

    @property
    def error(self) -> BaseException | None:
        with self._lock:
            return self._error

    @property
    def cancel_requested(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        """Ask the task to stop. A pending task never starts; a running one stops at its next
        :meth:`TaskContext.check_cancelled`."""
        self._cancel.set()

    def wait(self, timeout: float | None = None) -> bool:
        """Wait until the task reaches a final state; ``False`` on timeout."""
        return self._done.wait(timeout)

    def result(self, timeout: float | None = None) -> T:
        """Return the result, or raise the task's error (``TaskCancelledError`` if cancelled)."""
        if not self.wait(timeout):
            raise TimeoutError(f"task {self.task_id} still running")
        with self._lock:
            if self._state is TaskState.SUCCEEDED:
                return self._result  # type: ignore[return-value]
            if self._state is TaskState.CANCELLED:
                raise TaskCancelledError(f"task {self.task_id} cancelled")
            assert self._error is not None
            raise self._error

    # Internal API used by TaskManager.
    def set_progress(self, fraction: float | None, message: str) -> None:
        with self._lock:
            self._fraction = fraction
            self._message = message

    def _set_state(self, state: TaskState) -> None:
        with self._lock:
            self._state = state

    def _finish(
        self, state: TaskState, result: T | None = None, error: BaseException | None = None
    ) -> None:
        with self._lock:
            self._state = state
            self._result = result
            self._error = error
        self._done.set()


class TaskManager:
    """Runs tasks on a small thread pool and publishes their lifecycle on the bus."""

    def __init__(self, bus: EventBus | None = None, max_workers: int = DEFAULT_WORKERS) -> None:
        self._bus = bus
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="aerostudy-task"
        )
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._handles: dict[int, TaskHandle[object]] = {}
        self._closed = False

    def submit[T](self, title: str, fn: Callable[[TaskContext], T]) -> TaskHandle[T]:
        with self._lock:
            if self._closed:
                raise TaskError("task manager is shut down", title=title)
            handle: TaskHandle[T] = TaskHandle(next(self._ids), title)
            self._handles[handle.task_id] = handle  # type: ignore[assignment]
        handle._future = self._executor.submit(self._run, handle, fn)  # pyright: ignore[reportPrivateUsage]
        return handle

    def active(self) -> list[TaskHandle[object]]:
        with self._lock:
            return [h for h in self._handles.values() if h.state not in FINAL_STATES]

    def _publish(self, event: object) -> None:
        if self._bus is not None:
            self._bus.publish(event)

    def _run[T](self, handle: TaskHandle[T], fn: Callable[[TaskContext], T]) -> None:
        if handle.cancel_requested:
            self._end(handle, TaskState.CANCELLED)
            return
        handle._set_state(TaskState.RUNNING)  # pyright: ignore[reportPrivateUsage]
        self._publish(TaskStarted(handle.task_id, handle.title))
        context = TaskContext(handle, self._bus)  # type: ignore[arg-type]
        try:
            result = fn(context)
        except TaskCancelledError:
            self._end(handle, TaskState.CANCELLED)
            return
        except Exception as exc:  # noqa: BLE001 - task boundary: reported to the UI and logged
            _log.exception("Task %d (%s) failed", handle.task_id, handle.title)
            self._end(handle, TaskState.FAILED, error=exc)
            return
        if handle.cancel_requested:
            # Finished after cancellation was requested: the result is discarded.
            self._end(handle, TaskState.CANCELLED)
            return
        self._end(handle, TaskState.SUCCEEDED, result=result)

    def _end[T](
        self,
        handle: TaskHandle[T],
        state: TaskState,
        result: T | None = None,
        error: Exception | None = None,
    ) -> None:
        handle._finish(state, result, error)  # pyright: ignore[reportPrivateUsage]
        message_key: str | None = None
        params: dict[str, str | int | float] = {}
        if state is TaskState.CANCELLED:
            message_key = "task.cancelled"
        elif state is TaskState.FAILED:
            if isinstance(error, AeroStudyError):
                message_key, params = error.message_key, dict(error.params)
            else:
                message_key = "error.task_failed"
            params.setdefault("title", handle.title)
        self._publish(
            TaskFinished(
                handle.task_id, handle.title, state, message_key, tuple(sorted(params.items()))
            )
        )

    def shutdown(self, wait: bool = True, timeout: float | None = None) -> bool:
        """Cancel every task and stop the pool. Returns ``True`` if all tasks ended in time."""
        with self._lock:
            self._closed = True
            handles = list(self._handles.values())
        for handle in handles:
            handle.cancel()
        self._executor.shutdown(wait=False, cancel_futures=True)
        for handle in handles:
            future = handle._future  # pyright: ignore[reportPrivateUsage]
            if future is not None and future.cancelled() and handle.state not in FINAL_STATES:
                self._end(handle, TaskState.CANCELLED)
        if not wait:
            return all(h.state in FINAL_STATES for h in handles)
        return all(h.wait(timeout) for h in handles)
