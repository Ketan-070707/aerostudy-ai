from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from sqlalchemy import select

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.database.models import FlashCard
from aerostudy.exams.marking import Reviews, assess
from aerostudy.exams.papers import Attempt, Item, PaperError, Papers, prepare


def test_review(tmp_path: Path) -> None:
    db = Database(tmp_path / "review.db")
    migrate.upgrade(db.engine, "0011")
    papers = Papers(db)
    run = papers.start(
        "Test",
        prepare(
            [
                Item("A", "moment", 4, 2, "M"),
                Item("A", "mc", 1, 1, "Unit", "Force?", "N", "Pa|N"),
                Item("B", "open", 3, 1, "Method", "Q", "K"),
                Item("C", "open", 2, 1, "Method", "Q", "K"),
            ],
            4,
        ),
        0,
    )
    with pytest.raises(PaperError):
        assess(run, {})
    ex = run.items[0].exercise
    assert ex
    for i, answer in enumerate([ex.answer, "Pa", "text"]):
        papers.change(run, 2, index=i)
        papers.change(run, 3, answer=answer)
    papers.change(run, 4, finish=True)
    migrate.upgrade(db.engine)
    reviews = Reviews(db)
    assert reviews.history() == [(run.id, "Test")]
    assert assess(run, {}).score is None
    for bad in [{0: 1.0}, {2: -1.0}, {2: 3.1}, {2: float("nan")}, {3: 2.0}]:
        with pytest.raises(PaperError):
            assess(run, bad)
    reviews.save(run.id, 2, 1.5)
    result = assess(*reviews.load(run.id))
    assert result.score == 11
    assert result.codes == ["correct", "wrong", "open", "blank"]
    assert result.errors == [1, 2, 3]
    assert not reviews.plan()
    with db.session() as s:
        assert not list(s.scalars(select(FlashCard)))
    cards = {i: (f"Q{i}", "K") for i in result.errors}
    with pytest.raises(PaperError):
        reviews.approve(run.id, {1: ("Force ?", "N"), 2: ("", "")})
    assert not reviews.plan()
    reviews.approve(run.id, cards)
    assert len(reviews.plan()) == 3
    with pytest.raises(PaperError):
        reviews.approve(run.id, cards)
    with db.session() as s:
        assert len(list(s.scalars(select(FlashCard)))) == 3
    db.close()


@given(st.lists(st.tuples(st.integers(1, 100), st.booleans()), min_size=1, max_size=30))
def test_weighted_scale(rows: list[tuple[int, bool]]) -> None:
    questions = prepare([Item("A", "mc", n, 1, "Unit", "Force?", "N", "Pa|N") for n, _ in rows], 1)
    run = Attempt(1, "A", questions, ["N" if right else "" for _, right in rows], 0, 0, True, 1)
    result = assess(run, {})
    assert result.score == round(20 * sum(n for n, ok in rows if ok) / sum(n for n, _ in rows), 2)
    assert result.errors == [i for i, (_, ok) in enumerate(rows) if not ok]
