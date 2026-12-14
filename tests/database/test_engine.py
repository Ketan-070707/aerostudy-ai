from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text

from aerostudy.core.errors import DatabaseError
from aerostudy.database import migrate
from aerostudy.database.engine import Database
from aerostudy.database.models import AppMeta


@pytest.fixture
def db(isolated_data_dir: Path) -> Iterator[Database]:
    database = Database(isolated_data_dir / "test.db")
    migrate.upgrade(database.engine)
    yield database
    database.close()


def test_wal_and_foreign_keys_are_on(db: Database) -> None:
    assert db.pragma("journal_mode") == "wal"
    assert db.pragma("foreign_keys") == 1
    assert db.pragma("busy_timeout") == 5000


def test_pragma_name_is_validated(db: Database) -> None:
    with pytest.raises(ValueError):
        db.pragma("journal_mode; DROP TABLE app_meta")


def test_session_commits_on_success(db: Database) -> None:
    with db.session() as session:
        session.add(AppMeta(key="k", value="v"))
    with db.session() as session:
        assert session.get(AppMeta, "k") is not None


def test_session_rolls_back_database_errors(db: Database) -> None:
    with db.session() as session:
        session.add(AppMeta(key="k", value="v"))
    with pytest.raises(DatabaseError), db.session() as session:
        session.add(AppMeta(key="other", value="x"))
        session.add(AppMeta(key="k", value="duplicate"))
        session.flush()
    with db.session() as session:
        assert session.scalars(select(AppMeta.key)).all() == ["k"]


def test_session_rolls_back_other_errors(db: Database) -> None:
    with pytest.raises(KeyError), db.session() as session:
        session.add(AppMeta(key="lost", value="v"))
        session.flush()
        raise KeyError("application error")
    with db.session() as session:
        assert session.get(AppMeta, "lost") is None


def test_ddl_is_transactional(db: Database) -> None:
    """Without our BEGIN handling, pysqlite would commit CREATE TABLE immediately."""
    with pytest.raises(RuntimeError), db.engine.begin() as conn:
        conn.execute(text("CREATE TABLE should_vanish (id INTEGER)"))
        raise RuntimeError("abort")
    assert "should_vanish" not in inspect(db.engine).get_table_names()


def test_path_with_spaces_and_accents(tmp_path: Path) -> None:
    folder = tmp_path / "Données d'étude"
    folder.mkdir()
    database = Database(folder / "aéro study.db")
    try:
        migrate.upgrade(database.engine)
        assert (folder / "aéro study.db").is_file()
    finally:
        database.close()
