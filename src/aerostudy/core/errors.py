"""Exception hierarchy shared by every AeroStudy module.

Each error carries an i18n key (``message_key``) and its parameters, so the interface can
show a translated explanation while the log keeps the technical detail.
"""

from __future__ import annotations


class AeroStudyError(Exception):
    """Base class of all errors raised on purpose by AeroStudy."""

    default_message_key = "error.generic"

    def __init__(
        self,
        detail: str = "",
        *,
        message_key: str | None = None,
        **params: str | int | float,
    ) -> None:
        super().__init__(detail or self.__class__.__name__)
        self.detail = detail
        self.message_key = message_key or self.default_message_key
        self.params: dict[str, str | int | float] = dict(params)


class PathError(AeroStudyError):
    """A data folder cannot be located or created."""

    default_message_key = "error.paths"


class ConfigError(AeroStudyError):
    """Settings cannot be read or written."""

    default_message_key = "error.config"


class I18nError(AeroStudyError):
    """A translation catalogue is missing or invalid."""

    default_message_key = "error.i18n"


class TaskError(AeroStudyError):
    """A background task failed."""

    default_message_key = "error.task_failed"


class TaskCancelledError(AeroStudyError):
    """Raised inside a background task when cancellation was requested."""

    default_message_key = "task.cancelled"


class DatabaseError(AeroStudyError):
    """A database operation failed (the transaction was rolled back)."""

    default_message_key = "error.database"


class MigrationError(DatabaseError):
    """A schema migration failed; the transaction was rolled back."""

    default_message_key = "error.migration"


class DatabaseNewerError(MigrationError):
    """The database was created by a newer version of AeroStudy."""

    default_message_key = "error.database_newer"


class BackupError(AeroStudyError):
    """A backup could not be created or restored."""

    default_message_key = "error.backup"


class InvalidBackupError(BackupError):
    """The chosen file is not a valid AeroStudy backup."""

    default_message_key = "error.backup_invalid"


class ShortcutError(ConfigError):
    """Invalid or conflicting keyboard shortcut."""

    default_message_key = "error.shortcut"


class DataControlError(AeroStudyError):
    """Export or deletion of the user's data refused or failed."""

    default_message_key = "error.data_control"


class DocumentRejectedError(AeroStudyError):
    """A file cannot be imported (wrong type, too large, unsafe, unreadable…).

    ``message_key`` says why, in words the student understands; ``params["name"]`` is the
    file name.
    """

    default_message_key = "import.rejected.unreadable"
