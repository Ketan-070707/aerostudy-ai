"""SQLite engine: WAL journal, foreign keys, real transactions, one unit of work per session.

The Python ``sqlite3`` driver normally decides on its own when to open a transaction and
commits DDL statements immediately. We disable that behaviour and emit ``BEGIN`` ourselves,
so that every transaction, schema migrations included, is all-or-nothing (SQLAlchemy recipe
"Serializable isolation / Savepoints / Transactional DDL" for pysqlite).
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Final

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from aerostudy.core.errors import DatabaseError

_log = logging.getLogger(__name__)

BUSY_TIMEOUT_MS: Final = 5000


def _on_connect(dbapi_connection: Any, _record: Any) -> None:
    conn: sqlite3.Connection = dbapi_connection
    conn.isolation_level = None  # we emit BEGIN ourselves (see module docstring)
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    finally:
        cursor.close()


def _on_begin(conn: Connection) -> None:
    conn.exec_driver_sql("BEGIN")


def make_engine(path: Path) -> Engine:
    """Create an engine for the SQLite file at ``path`` (the folder must exist)."""
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    event.listen(engine, "connect", _on_connect)
    event.listen(engine, "begin", _on_begin)
    return engine


class Database:
    """Owns the engine and hands out sessions (one unit of work each)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.engine = make_engine(path)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def session(self) -> Generator[Session]:
        """Commit if the block succeeds, roll back otherwise."""
        session = self._sessions()
        try:
            yield session
            session.commit()
        except SQLAlchemyError as exc:
            session.rollback()
            _log.exception("Database transaction failed")
            raise DatabaseError(str(exc)) from exc
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    def pragma(self, name: str) -> object:
        """Read a PRAGMA value (diagnostics and tests)."""
        if not name.replace("_", "").isalpha():
            raise ValueError(f"invalid pragma name {name!r}")
        with self.engine.connect() as conn:
            return conn.exec_driver_sql(f"PRAGMA {name}").scalar()

    def close(self) -> None:
        """Release every connection (required before copying or replacing the file)."""
        self.engine.dispose()
