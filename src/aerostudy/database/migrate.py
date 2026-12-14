"""Run the embedded Alembic migrations on an AeroStudy database.

There is no ``alembic.ini``: the configuration is built in code and the migrations always
run on the connection we give them, inside one transaction (all or nothing).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

from aerostudy.core.errors import DatabaseNewerError, MigrationError

_log = logging.getLogger(__name__)

MIGRATIONS_DIR: Final = Path(__file__).resolve().parent / "migrations"


def alembic_config() -> Config:
    config = Config()
    # ConfigParser interpolation: a literal "%" must be doubled.
    config.set_main_option("script_location", str(MIGRATIONS_DIR).replace("%", "%%"))
    return config


def script_directory() -> ScriptDirectory:
    return ScriptDirectory.from_config(alembic_config())


def head_revision() -> str:
    head = script_directory().get_current_head()
    if head is None:
        raise MigrationError("no migration found")
    return head


def known_revisions() -> set[str]:
    return {rev.revision for rev in script_directory().walk_revisions()}


def current_revision(engine: Engine) -> str | None:
    """Revision stored in the database, ``None`` for a new (empty) database."""
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def needs_upgrade(engine: Engine) -> bool:
    return current_revision(engine) != head_revision()


def upgrade(engine: Engine, target: str = "head") -> None:
    """Upgrade the schema in a single transaction.

    Refuses a database whose revision is unknown to this version of the code (created by a
    newer AeroStudy): touching it could destroy data.
    """
    current = current_revision(engine)
    if current is not None and current not in known_revisions():
        raise DatabaseNewerError(f"database revision {current!r} is unknown to this version")
    config = alembic_config()
    try:
        with engine.begin() as conn:
            config.attributes["connection"] = conn
            command.upgrade(config, target)
    except Exception as exc:  # any failing script: rolled back, logged, re-raised
        _log.exception("Migration from %s to %s failed (rolled back)", current, target)
        raise MigrationError(f"migration from {current} to {target} failed: {exc}") from exc
    _log.info("Database migrated from %s to %s", current, current_revision(engine))
