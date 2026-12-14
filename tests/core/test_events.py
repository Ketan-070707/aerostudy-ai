from dataclasses import dataclass

import pytest

from aerostudy.core.events import EventBus


@dataclass(frozen=True)
class Base:
    value: int


@dataclass(frozen=True)
class Child(Base):
    pass


def test_publish_reaches_subscribers_of_type_and_base() -> None:
    bus = EventBus()
    seen: list[str] = []
    bus.subscribe(Base, lambda e: seen.append(f"base {e.value}"))
    bus.subscribe(Child, lambda e: seen.append(f"child {e.value}"))
    bus.publish(Child(1))
    bus.publish(Base(2))
    assert sorted(seen) == ["base 1", "base 2", "child 1"]


def test_unsubscribe_stops_delivery_and_is_idempotent() -> None:
    bus = EventBus()
    seen: list[int] = []
    unsubscribe = bus.subscribe(Base, lambda e: seen.append(e.value))
    bus.publish(Base(1))
    unsubscribe()
    unsubscribe()
    bus.publish(Base(2))
    assert seen == [1]
    assert bus.handler_count(Base) == 0


def test_failing_handler_does_not_block_others(caplog: pytest.LogCaptureFixture) -> None:
    bus = EventBus()
    seen: list[int] = []

    def broken(_: Base) -> None:
        raise RuntimeError("handler bug")

    bus.subscribe(Base, broken)
    bus.subscribe(Base, lambda e: seen.append(e.value))
    bus.publish(Base(3))
    assert seen == [3]
    assert "Event handler failed" in caplog.text


def test_unrelated_events_are_ignored() -> None:
    bus = EventBus()
    seen: list[object] = []
    bus.subscribe(Child, seen.append)
    bus.publish(Base(1))
    bus.publish("text")
    assert seen == []
