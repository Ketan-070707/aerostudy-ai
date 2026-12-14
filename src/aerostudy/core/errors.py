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
