"""Read the complete graded recall history without touching FSRS scheduling."""

from datetime import UTC, datetime

from sqlalchemy import select

from aerostudy.database.engine import Database
from aerostudy.database.models import FlashCard, FlashReview
from aerostudy.revision.mastery import Answer, Mastery, mastery


def deck_chapter(deck_id: int) -> str:
    """Local identity follows a deck through renames, independent of display language."""
    return f"flashcards:deck:{deck_id}"


def recall_fraction(rating: int) -> float:
    if rating not in (1, 2, 3, 4):
        raise ValueError("Invalid FSRS rating")
    return float(rating > 1)


def deck_mastery(db: Database, deck_id: int, as_of: datetime) -> Mastery | None:
    chapter = deck_chapter(deck_id)
    query = (
        select(FlashReview.reviewed, FlashReview.rating)
        .join_from(FlashReview, FlashCard)
        .where(FlashCard.deck_id == deck_id, FlashReview.first.is_(False))
    )
    with db.session() as session:
        # The flashcard service persists naive UTC timestamps.
        answers = (
            Answer(chapter, stamp.replace(tzinfo=UTC), recall_fraction(rating))
            for stamp, rating in session.execute(query)
        )
        return mastery(chapter, answers, as_of)
