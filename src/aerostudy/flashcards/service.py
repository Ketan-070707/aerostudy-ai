"""Local spaced repetition. Only the SQLite boundary uses naive UTC."""

from dataclasses import dataclass
from datetime import UTC, datetime

from fsrs import Card, Rating, Scheduler
from sqlalchemy import Integer, func, select, update

from aerostudy.database.engine import Database
from aerostudy.database.models import FlashCard, FlashDeck, FlashReview
from aerostudy.flashcards.transfer import Draft


@dataclass(frozen=True)
class Stats:
    due: int
    retention: float | None


def _utc(now: datetime) -> datetime:
    if now.utcoffset() is None:
        raise ValueError("timezone required")
    return now.astimezone(UTC)


def schedule(card_id: int, state: str, rating: int, now: datetime) -> tuple[str, datetime]:
    now = _utc(now)
    card = Card.from_json(state) if state else Card(card_id=card_id, due=now)
    updated, _ = Scheduler(enable_fuzzing=False).review_card(card, Rating(rating), now)
    return updated.to_json(), updated.due


class Flashcards:
    def __init__(self, db: Database) -> None:
        self.db = db

    def deck(self, subject: str, chapter: str) -> int:
        subject, chapter = subject.strip(), chapter.strip()
        if not subject or not chapter:
            raise ValueError("empty deck")
        with self.db.session() as s:
            deck = s.scalar(select(FlashDeck).filter_by(subject=subject, chapter=chapter))
            if deck is None:
                deck = FlashDeck(subject=subject, chapter=chapter)
                s.add(deck)
                s.flush()
            return deck.id

    def decks(self) -> list[FlashDeck]:
        with self.db.session() as s:
            return list(s.scalars(select(FlashDeck).order_by(FlashDeck.subject, FlashDeck.chapter)))

    def due_counts(self, now: datetime) -> dict[int, int]:
        query = (
            select(FlashCard.deck_id, func.count())
            .where(FlashCard.due <= _utc(now).replace(tzinfo=None))
            .group_by(FlashCard.deck_id)
        )
        with self.db.session() as s:
            return {deck: count for deck, count in s.execute(query)}

    def add(
        self, deck: int, kind: str, front: str, back: str, now: datetime, image: bytes | None = None
    ) -> None:
        front, back = front.strip(), back.strip()
        if not front or not back or kind not in {"basic", "cloze", "formula", "image"}:
            raise ValueError("invalid card")
        if (kind == "image") != bool(image) or (kind == "cloze" and "[…]" not in front):
            raise ValueError("missing prompt")
        with self.db.session() as s:
            s.add(
                FlashCard(
                    deck_id=deck,
                    kind=kind,
                    front=front,
                    back=back,
                    image=image,
                    state="",
                    due=_utc(now).replace(tzinfo=None),
                )
            )

    def next_due(self, deck: int, now: datetime) -> FlashCard | None:
        with self.db.session() as s:
            return s.scalar(
                select(FlashCard)
                .where(FlashCard.deck_id == deck, FlashCard.due <= _utc(now).replace(tzinfo=None))
                .order_by(FlashCard.due, FlashCard.id)
                .limit(1)
            )

    def review(self, card_id: int, rating: int, now: datetime) -> datetime:
        stamp = _utc(now).replace(tzinfo=None)
        with self.db.session() as s:
            card = s.get(FlashCard, card_id)
            if card is None or card.due > stamp:
                raise ValueError("not due")
            first = not card.state
            state, due = schedule(card_id, card.state, rating, now)
            changed = s.scalar(
                update(FlashCard)
                .where(FlashCard.id == card_id, FlashCard.state == card.state)
                .values(state=state, due=due.replace(tzinfo=None))
                .returning(FlashCard.id)
            )
            if changed is None:
                raise ValueError("already rated")
            s.add(FlashReview(card_id=card_id, rating=rating, reviewed=stamp, first=first))
            return due

    def history(self, deck: int) -> list[FlashReview]:
        with self.db.session() as s:
            return list(
                s.scalars(
                    select(FlashReview)
                    .join(FlashCard)
                    .where(FlashCard.deck_id == deck)
                    .order_by(FlashReview.reviewed.desc(), FlashReview.id.desc())
                    .limit(50)
                )
            )

    def stats(self, now: datetime, deck: int | None = None) -> Stats:
        due = (
            select(func.count())
            .select_from(FlashCard)
            .where(FlashCard.due <= _utc(now).replace(tzinfo=None))
        )
        # Count recall only after initial exposure. Again is the only failed rating.
        recall = (
            select(func.avg((FlashReview.rating > 1).cast(Integer)))
            .join_from(FlashReview, FlashCard)
            .where(FlashReview.first.is_(False))
        )
        if deck is not None:
            due = due.where(FlashCard.deck_id == deck)
            recall = recall.where(FlashCard.deck_id == deck)
        with self.db.session() as s:
            value = s.scalar(recall)
            return Stats(s.scalar(due) or 0, None if value is None else float(value) * 100)

    def accept(
        self, deck: int, rows: list[Draft], now: datetime, source: str | None = None
    ) -> None:
        stamp = _utc(now).replace(tzinfo=None)
        with self.db.session() as s:
            for row in rows:
                row.checked()
                s.add(
                    FlashCard(
                        deck_id=deck,
                        front=row.front,
                        back=row.back,
                        kind="basic",
                        due=stamp,
                        state="",
                        source=source,
                    )
                )

    def text_cards(self, deck: int) -> list[Draft]:
        query = (
            select(FlashCard.front, FlashCard.back)
            .where(FlashCard.deck_id == deck, FlashCard.kind != "image")
            .order_by(FlashCard.id)
        )
        with self.db.session() as s:
            return [Draft(front, back) for front, back in s.execute(query)]
