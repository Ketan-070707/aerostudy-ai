from datetime import UTC, datetime
from pathlib import Path

import pytest

from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.flashcards.service import Flashcards
from aerostudy.flashcards.transfer import Draft, TransferError, decode, encode, proposals


@pytest.mark.parametrize("separator", [",", "\t", ";"])
def test_round_trip(separator: str) -> None:
    rows = [Draft('#é,"a";\tb', "a\nb"), Draft("2+2", "4")]
    assert decode(b"\xef\xbb\xbf" + encode(rows, separator)) == rows


def test_anki() -> None:
    assert decode(b"#separator:tab\n#html:false\nA\tB\ttag\n") == [Draft("A", "B")]
    assert decode(b"a;b\nc;d") == [Draft("a", "b"), Draft("c", "d")]


@pytest.mark.parametrize("data", [b"", b"x,y\nbad", b"x,", b"x,\xff", b'a,"b', b"a,b\x00"])
def test_invalid(data: bytes) -> None:
    with pytest.raises(TransferError):
        decode(data)


def test_proposals() -> None:
    assert proposals('[{"front":"q","back":"r","page":"fake"}]') == [Draft("q", "r")]
    for invalid in ("[]", '[{"front":1,"back":"a"}]', "not json"):
        with pytest.raises(TransferError):
            proposals(invalid)


def test_upgrade_and_batch(tmp_path: Path) -> None:
    db = Database(tmp_path / "cards.db")
    try:
        migrate.upgrade(db.engine, "0008")
        with db.engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO flash_decks VALUES(1,'A','B')")
            conn.exec_driver_sql(
                "INSERT INTO flash_cards(deck_id,kind,front,back,due,state) "
                "VALUES(1,'basic','a','b','2020-01-01','')"
            )
        migrate.upgrade(db.engine)
        store = Flashcards(db)
        now = datetime.now(UTC)
        old = store.next_due(1, now)
        assert old and old.source is None
        store.review(old.id, 3, now)
        with pytest.raises(TransferError):
            store.accept(1, [Draft("new", "a"), Draft("", "x")], now)
        assert store.stats(now).due == 0
        store.accept(1, [Draft("new", "a")], now, "cours · Page 2")
        new = store.next_due(1, now)
        assert new and new.source == "cours · Page 2"
        assert store.text_cards(1) == [Draft("a", "b"), Draft("new", "a")]
    finally:
        db.close()
