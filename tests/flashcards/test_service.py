from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.database.models import AppMeta
from aerostudy.flashcards.service import Flashcards, schedule

NOW = datetime(2026, 12, 17, 12, tzinfo=UTC)


@given(st.lists(st.integers(1, 4), min_size=1, max_size=24))
def test_repeatable(ratings: list[int]) -> None:
    def replay() -> list[str]:
        now = NOW
        state = ""
        result: list[str] = []
        for rating in ratings:
            state, due = schedule(5, state, rating, now)
            assert due > now
            now = due
            result.append(state)
        return result

    assert replay() == replay()


def test_review(tmp_path: Path) -> None:
    db = Database(tmp_path / "cards.db")
    try:
        migrate.upgrade(db.engine, "0007")
        with db.session() as session:
            session.add(AppMeta(key="keep", value="yes"))
        migrate.upgrade(db.engine)
        with db.session() as session:
            meta = session.get(AppMeta, "keep")
            assert meta and meta.value == "yes"
        cards = Flashcards(db)
        deck = cards.deck(" Mécanique ", "Forces")
        assert cards.deck("Mécanique", "Forces") == deck
        other = cards.deck("Mécanique", "Énergie")
        for kind in ("image", "cloze", "unknown"):
            with pytest.raises(ValueError):
                cards.add(deck, kind, "A", "B", NOW)
        cards.add(deck, "basic", "A", "B", NOW)
        cards.add(other, "formula", "Force", "F=ma", NOW)
        assert cards.stats(NOW).due == 2
        card = cards.next_due(deck, NOW)
        assert card and card.front == "A"
        due = cards.review(card.id, 1, NOW)
        assert due == NOW + timedelta(minutes=1)
        assert cards.next_due(deck, due - timedelta(microseconds=1)) is None
        with pytest.raises(ValueError):
            cards.review(card.id, 4, NOW)
        assert cards.stats(due, deck).retention is None
        cards.review(card.id, 4, due)
        stats = cards.stats(due, deck)
        assert stats.due == 0 and stats.retention == 100
        assert [r.rating for r in cards.history(deck)] == [4, 1]
        assert cards.stats(due).due == 1
        assert len(cards.decks()) == 2
    finally:
        db.close()
