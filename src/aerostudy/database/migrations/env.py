"""Alembic environment. AeroStudy always passes its own connection (``attributes["connection"]``);
there is no ``alembic.ini`` and no URL in configuration."""

from __future__ import annotations

from alembic import context
from sqlalchemy import Connection

from aerostudy.core.errors import MigrationError
from aerostudy.database.models import Base

connection = context.config.attributes.get("connection")
if not isinstance(connection, Connection):
    raise MigrationError("migrations must be run through aerostudy.database.migrate")

context.configure(
    connection=connection,
    target_metadata=Base.metadata,
    render_as_batch=True,  # SQLite cannot ALTER most things: use batch (copy-and-move) mode
    compare_type=True,
)
with context.begin_transaction():
    context.run_migrations()
