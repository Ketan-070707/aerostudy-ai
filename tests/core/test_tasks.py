import threading
import time
from collections.abc import Iterator

import pytest

from aerostudy.core.errors import PathError, TaskCancelledError, TaskError
from aerostudy.core.events import EventBus
from aerostudy.core.tasks import (
    TaskContext,
    TaskFinished,
    TaskManager,
    TaskProgressed,
    TaskStarted,
    TaskState,
)

TIMEOUT = 5.0


@pytest.fixture
def bus() -> EventBus:
    return EventBus()


@pytest.fixture
def manager(bus: EventBus) -> Iterator[TaskManager]:
    m = TaskManager(bus, max_workers=2)
    yield m
    assert m.shutdown(timeout=TIMEOUT)


def test_success_with_progress_events(manager: TaskManager, bus: EventBus) -> None:
    events: list[object] = []
    bus.subscribe(object, events.append)

    def job(ctx: TaskContext) -> int:
        for i in range(4):
            ctx.report((i + 1) / 4, f"step {i + 1}")
        return 42

    handle = manager.submit("Compute", job)
    assert handle.result(TIMEOUT) == 42
    assert handle.state is TaskState.SUCCEEDED
    assert handle.progress == (1.0, "step 4")
    assert isinstance(events[0], TaskStarted)
    assert [e.fraction for e in events if isinstance(e, TaskProgressed)] == [0.25, 0.5, 0.75, 1.0]
    finished = events[-1]
    assert isinstance(finished, TaskFinished)
    assert finished.state is TaskState.SUCCEEDED
    assert finished.message_key is None


def test_progress_is_clamped(manager: TaskManager) -> None:
    def job(ctx: TaskContext) -> None:
        ctx.report(1.7, "too much")

    handle = manager.submit("Clamp", job)
    handle.wait(TIMEOUT)
    assert handle.progress == (1.0, "too much")


def test_cancel_running_task_stops_within_one_second(manager: TaskManager) -> None:
    started = threading.Event()

    def endless(ctx: TaskContext) -> None:
        started.set()
        while True:
            ctx.check_cancelled()
            time.sleep(0.01)

    handle = manager.submit("Endless", endless)
    assert started.wait(TIMEOUT)
    t0 = time.monotonic()
    handle.cancel()
    assert handle.wait(1.0)
    assert time.monotonic() - t0 < 1.0
    assert handle.state is TaskState.CANCELLED
    with pytest.raises(TaskCancelledError):
        handle.result(0)


def test_pending_task_cancelled_never_runs(bus: EventBus) -> None:
    manager = TaskManager(bus, max_workers=1)
    gate = threading.Event()
    ran: list[str] = []
    blocker = manager.submit("Blocker", lambda ctx: gate.wait(TIMEOUT))
    pending = manager.submit("Pending", lambda ctx: ran.append("ran"))
    pending.cancel()
    gate.set()
    assert pending.wait(TIMEOUT)
    assert blocker.wait(TIMEOUT)
    assert pending.state is TaskState.CANCELLED
    assert ran == []
    assert manager.shutdown(timeout=TIMEOUT)


def test_result_after_cancel_request_is_discarded(manager: TaskManager) -> None:
    started, release = threading.Event(), threading.Event()

    def ignores_cancel(ctx: TaskContext) -> str:
        started.set()
        release.wait(TIMEOUT)
        return "late"

    handle = manager.submit("Late", ignores_cancel)
    assert started.wait(TIMEOUT)
    handle.cancel()
    release.set()
    assert handle.wait(TIMEOUT)
    assert handle.state is TaskState.CANCELLED


def test_error_is_reported_with_generic_message(manager: TaskManager, bus: EventBus) -> None:
    finished: list[TaskFinished] = []
    bus.subscribe(TaskFinished, finished.append)

    def broken(ctx: TaskContext) -> None:
        raise ValueError("bad input")

    handle = manager.submit("Import", broken)
    with pytest.raises(ValueError, match="bad input"):
        handle.result(TIMEOUT)
    assert handle.state is TaskState.FAILED
    assert isinstance(handle.error, ValueError)
    assert finished[0].message_key == "error.task_failed"
    assert dict(finished[0].params) == {"title": "Import"}


def test_aerostudy_error_keeps_its_message(manager: TaskManager, bus: EventBus) -> None:
    finished: list[TaskFinished] = []
    bus.subscribe(TaskFinished, finished.append)

    def broken(ctx: TaskContext) -> None:
        raise PathError("disk", path="C:\\x")

    manager.submit("Copy", broken).wait(TIMEOUT)
    assert finished[0].message_key == "error.paths"
    assert dict(finished[0].params) == {"path": "C:\\x", "title": "Copy"}


def test_result_timeout(manager: TaskManager) -> None:
    release = threading.Event()
    handle = manager.submit("Slow", lambda ctx: release.wait(TIMEOUT))
    with pytest.raises(TimeoutError):
        handle.result(0.05)
    release.set()


def test_active_lists_running_tasks(manager: TaskManager) -> None:
    started, release = threading.Event(), threading.Event()

    def job(ctx: TaskContext) -> None:
        started.set()
        release.wait(TIMEOUT)

    handle = manager.submit("Active", job)
    assert started.wait(TIMEOUT)
    assert handle in manager.active()
    release.set()
    handle.wait(TIMEOUT)
    assert manager.active() == []


def test_shutdown_cancels_everything_and_refuses_new_tasks(bus: EventBus) -> None:
    manager = TaskManager(bus, max_workers=1)

    def endless(ctx: TaskContext) -> None:
        while True:
            ctx.check_cancelled()
            time.sleep(0.01)

    running = manager.submit("Running", endless)
    queued = manager.submit("Queued", endless)
    assert manager.shutdown(timeout=TIMEOUT)
    assert running.state is TaskState.CANCELLED
    assert queued.state is TaskState.CANCELLED
    with pytest.raises(TaskError):
        manager.submit("Late", endless)


def test_tasks_do_not_run_in_calling_thread(manager: TaskManager) -> None:
    caller = threading.get_ident()
    handle = manager.submit("Thread", lambda ctx: threading.get_ident())
    assert handle.result(TIMEOUT) != caller
