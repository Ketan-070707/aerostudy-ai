"""Local API spending caps. Integer units are millionths of a US cent."""

from __future__ import annotations

import json
import os
import sys
import threading
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, cast
from uuid import uuid4

from aerostudy.ai.providers.base import ProviderError, Usage

CENT = 1_000_000
MAX_CENTS = 100_000_000
MAX_SIZE = 16 * 1024 * 1024
_lock = threading.Lock()


def usd(units: int) -> str:
    return (
        f"${Decimal(units) / (100 * CENT):.8f}".rstrip("0").rstrip(".")
        if units % CENT
        else f"${Decimal(units) / (100 * CENT):.2f}"
    )


def _positive(value: int) -> bool:
    return type(value) is int and value > 0


@dataclass(frozen=True)
class Rate:
    prompt: int
    answer: int
    long_prompt: int
    long_answer: int

    def cost(self, inputs: int, outputs: int, threshold: int) -> int:
        if type(inputs) is not int or type(outputs) is not int or min(inputs, outputs) < 0:
            raise ValueError
        if inputs > threshold:
            return inputs * self.long_prompt + outputs * self.long_answer
        return inputs * self.prompt + outputs * self.answer


@dataclass(frozen=True)
class Pricing:
    as_of: date
    threshold: int
    rates: dict[tuple[str, str], Rate]
    maximum: Rate

    def cost(self, provider: str, model: str, inputs: int, outputs: int) -> int:
        return self.rates.get((provider, model), self.maximum).cost(inputs, outputs, self.threshold)


@lru_cache(maxsize=1)
def pricing() -> Pricing:
    try:
        raw = json.loads((Path(__file__).parents[1] / "assets" / "pricing.json").read_bytes())
        rates = {
            (provider, model): Rate(*values)
            for provider, models in raw["rates"].items()
            for model, values in models.items()
        }
        if not rates or not _positive(raw["long_above"]):
            raise ValueError
        for rate in rates.values():
            if (
                not all(_positive(v) for v in asdict(rate).values())
                or rate.long_prompt < rate.prompt
                or rate.long_answer < rate.answer
            ):
                raise ValueError
        p = max(r.long_prompt for r in rates.values())
        a = max(r.long_answer for r in rates.values())
        return Pricing(date.fromisoformat(raw["as_of"]), raw["long_above"], rates, Rate(p, a, p, a))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ProviderError(message_key="online.budgetError") from exc


@dataclass(frozen=True)
class Totals:
    used: int = 0
    held: int = 0
    inputs: int = 0
    outputs: int = 0

    @property
    def committed(self) -> int:
        return self.used + self.held


@dataclass(frozen=True)
class Snapshot:
    daily: int
    monthly: int
    today: Totals
    month: Totals


@dataclass(frozen=True)
class Ticket:
    key: str
    provider: str
    model: str
    held: int


@dataclass
class _Ledger:
    version: int = 1
    daily: int = 0
    monthly: int = 0
    # ISO date -> [confirmed cost, input tokens, output tokens]
    days: dict[str, list[int]] = field(default_factory=dict[str, list[int]])
    # Random identifier -> [request date, reservation]. No prompts or credentials.
    pending: dict[str, tuple[str, int]] = field(default_factory=dict[str, tuple[str, int]])

    def validate(self) -> None:
        if type(self.version) is not int or self.version != 1:
            raise ValueError
        if any(type(n) is not int or not 0 <= n <= MAX_CENTS for n in (self.daily, self.monthly)):
            raise ValueError
        for key, values in self.days.items():
            if (
                type(values) is not list
                or date.fromisoformat(key).isoformat() != key
                or len(values) != 3
                or any(type(n) is not int or n < 0 for n in values)
            ):
                raise ValueError
        for day, amount in self.pending.values():
            if date.fromisoformat(day).isoformat() != day or not _positive(amount):
                raise ValueError

    def totals(self, prefix: str) -> Totals:
        entries = [row for day, row in self.days.items() if day.startswith(prefix)]
        held = sum(amount for day, amount in self.pending.values() if day.startswith(prefix))
        return Totals(
            sum(r[0] for r in entries), held, sum(r[1] for r in entries), sum(r[2] for r in entries)
        )

    def snapshot(self, day: str) -> Snapshot:
        return Snapshot(self.daily, self.monthly, self.totals(day), self.totals(day[:7]))


class Budget:
    def __init__(self, directory: Path, clock: Callable[[], date] = date.today) -> None:
        self.path = directory / "api-budget.json"
        self.clock = clock

    def _read(self) -> _Ledger:
        try:
            with self.path.open("rb") as stream:
                raw = stream.read(MAX_SIZE + 1)
        except FileNotFoundError:
            return _Ledger()
        if len(raw) > MAX_SIZE:
            raise ValueError
        decoded: object = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError
        data = cast(dict[str, Any], decoded)
        if set(data) != {
            "version",
            "daily",
            "monthly",
            "days",
            "pending",
        }:
            raise ValueError
        if type(data["days"]) is not dict or type(data["pending"]) is not dict:
            raise ValueError
        ledger = _Ledger(**data)
        ledger.validate()
        return ledger

    @contextmanager
    def _transaction(self) -> Generator[_Ledger, None, None]:
        # A stable lock file survives atomic replacement. Closing releases the OS lock.
        try:
            with _lock, self.path.with_suffix(".lock").open("a+b") as lock:
                lock.seek(0)
                if sys.platform == "win32":
                    import msvcrt

                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                ledger = self._read()
                yield ledger
                ledger.validate()
                encoded = json.dumps(asdict(ledger), separators=(",", ":")).encode()
                if len(encoded) > MAX_SIZE:
                    raise ValueError
                with NamedTemporaryFile(dir=self.path.parent, delete=False) as file:
                    tmp = Path(file.name)
                    try:
                        file.write(encoded)
                        file.flush()
                        os.fsync(file.fileno())
                    except OSError:
                        file.close()
                        tmp.unlink(missing_ok=True)
                        raise
                try:
                    tmp.replace(self.path)
                finally:
                    tmp.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
            raise ProviderError(message_key="online.budgetError") from exc

    def snapshot(self) -> Snapshot:
        try:
            return self._read().snapshot(self.clock().isoformat())
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
            raise ProviderError(message_key="online.budgetError") from exc

    def configure(
        self, daily: int, monthly: int, *, expected: tuple[int, int] | None = None
    ) -> None:
        """Caps in cents, zero disables requests. Never reset spending on edits."""
        with self._transaction() as ledger:
            if expected is not None and expected != (ledger.daily, ledger.monthly):
                raise ProviderError(message_key="online.budgetError")
            ledger.daily = daily
            ledger.monthly = monthly

    def reserve(self, provider: str, model: str, inputs: int, outputs: int) -> Ticket:
        if not _positive(inputs) or not _positive(outputs):
            raise ProviderError(message_key="online.invalidRequest")
        amount = pricing().cost(provider, model, inputs, outputs)
        ticket = Ticket(uuid4().hex, provider, model, amount)
        with self._transaction() as ledger:
            day = self.clock().isoformat()
            current = ledger.snapshot(day)
            if current.today.committed + amount > current.daily * CENT:
                raise ProviderError(message_key="online.dailyBlocked")
            if current.month.committed + amount > current.monthly * CENT:
                raise ProviderError(message_key="online.monthBlocked")
            ledger.pending[ticket.key] = (day, amount)
        return ticket

    def settle(self, ticket: Ticket, usage: Usage) -> None:
        if not usage.exact:
            return
        with self._transaction() as ledger:
            day, held = ledger.pending.pop(ticket.key)
            if ticket.held != held:
                raise ValueError
            amount = pricing().cost(
                ticket.provider, ticket.model, usage.prompt_tokens, usage.answer_tokens
            )
            row = ledger.days.setdefault(day, [0, 0, 0])
            row[0] += amount
            row[1] += usage.prompt_tokens
            row[2] += usage.answer_tokens
