from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.database.models import FlashDeck, FlashReview
from aerostudy.flashcards.service import Flashcards
from aerostudy.revision.recall import deck_chapter, deck_mastery, recall_fraction

NOW = datetime(2026, 12, 19, 12, tzinfo=UTC)


def test_conversion() -> None:
    assert [recall_fraction(i) for i in range(1, 5)] == [0, 1, 1, 1]
    for invalid in [0, 5]:
        with pytest.raises(ValueError):
            recall_fraction(invalid)
    assert deck_chapter(42) == "flashcards:deck:42"


def test_whole_history(tmp_path: Path) -> None:
    db = Database(tmp_path / "synthetic.db")
    try:
        migrate.upgrade(db.engine)
        cards = Flashcards(db)
        deck = cards.deck("Physics", "Units")
        other = cards.deck("Chemistry", "Units")
        cards.add(deck, "basic", "Force?", "N", NOW)
        card = cards.next_due(deck, NOW)
        assert card
        due = cards.review(card.id, 3, NOW)
        assert deck_mastery(db, deck, due) is None
        cards.review(card.id, 1, due)
        assert deck_mastery(db, deck, NOW) is None
        assert deck_mastery(db, other, due) is None
        later = due + timedelta(days=30)
        with db.session() as session:
            row = session.get(FlashDeck, deck)
            assert row
            row.chapter = "SI"
            for _ in range(50):
                session.add(
                    FlashReview(
                        card_id=card.id, reviewed=later.replace(tzinfo=None), first=False, rating=2
                    )
                )
        assert len(cards.history(deck)) == 50
        report = deck_mastery(db, deck, later)
        assert report and (report.total, report.last_seven_days) == (51, 50)
        assert report.percent == pytest.approx(100 * 50 / 50.5)
        assert deck_mastery(db, other, later) is None
    finally:
        db.close()
