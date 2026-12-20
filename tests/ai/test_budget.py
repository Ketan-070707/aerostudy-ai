from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest

from aerostudy.ai.budget import CENT, Budget, pricing, usd
from aerostudy.ai.providers.base import ProviderError, Usage


def test_pricing() -> None:
    prices = pricing()
    assert prices.as_of == date(2026, 12, 19)
    assert prices.cost("openai", "gpt-6.2-sol", 272000, 1) == 272000 * 200 + 1000
    assert prices.cost("openai", "gpt-6.2-sol", 272001, 1) == 272001 * 400 + 1500
    assert prices.cost("anthropic", "claude-sonnet-4-6", 1, 1) == 1800
    assert (
        prices.cost("anthropic", "gpt-6.2-sol", 1, 1)
        == prices.cost("openai", "unknown", 1, 1)
        == 7600
    )
    assert usd(1) == "$0.00000001" and usd(12 * CENT) == "$0.12"


def test_boundary_rollover_and_settlement(tmp_path: Path) -> None:
    day = date(2026, 12, 30)
    budget = Budget(tmp_path, lambda: day)
    with pytest.raises(ProviderError):
        budget.reserve("openai", "gpt-6.2-sol", 100, 1)
    budget.configure(1, 1)
    ticket = budget.reserve("openai", "gpt-6.2-sol", 2500, 500)
    assert ticket.held == CENT
    with pytest.raises(ProviderError) as err:
        budget.reserve("openai", "gpt-6.2-sol", 1, 1)
    assert err.value.message_key == "online.dailyBlocked"
    budget.configure(2, 1)
    day = date(2026, 12, 31)
    assert budget.snapshot().today.held == 0
    with pytest.raises(ProviderError) as err:
        budget.reserve("anthropic", "demo", 1, 1)
    assert err.value.message_key == "online.monthBlocked"
    budget.settle(ticket, Usage())
    assert budget.snapshot().month.held == CENT
    budget.settle(ticket, Usage(25, 2, exact=True))
    month = budget.snapshot().month
    assert (month.used, month.inputs, month.outputs, month.held) == (7000, 25, 2, 0)
    with pytest.raises(ProviderError):
        budget.settle(ticket, Usage(exact=True))
    assert budget.snapshot().month == month
    day = date(2027, 1, 1)
    assert budget.snapshot().month.committed == 0


def test_concurrent_reservations(tmp_path: Path) -> None:
    Budget(tmp_path).configure(1, 3)

    def attempt(_: int) -> bool:
        try:
            Budget(tmp_path).reserve("openai", "gpt-6.2-sol", 2500, 500)
            return True
        except ProviderError:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt, range(8))) == 1
    assert Budget(tmp_path).snapshot().today.held == CENT


def test_corrupt_and_invalid_limits(tmp_path: Path) -> None:
    budget = Budget(tmp_path)
    with pytest.raises(ProviderError):
        budget.configure(-1, 500)
    budget.path.write_bytes(b'{"version":1}')
    with pytest.raises(ProviderError):
        budget.configure(10, 10)
    with pytest.raises(ProviderError):
        budget.reserve("openai", "test", 1, 1)
    assert budget.path.read_bytes() == b'{"version":1}'
