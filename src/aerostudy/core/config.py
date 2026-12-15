"""Typed, persistent user settings.

Settings live in ``settings.json`` (UTF-8) inside the data folder. Rules:

- writes are atomic (temporary file, then ``os.replace``): a crash never leaves half a file;
- an unreadable file is never overwritten silently: it is kept aside as
  ``settings.corrupted-<timestamp>.json`` and defaults are used;
- an invalid or unknown value falls back to its default, and the problem is reported in
  :attr:`ConfigStore.issues` (and logged) so the interface can tell the user;
- each section can be reset on its own.
"""

from __future__ import annotations

import json
import logging
from dataclasses import MISSING, asdict, dataclass, field, fields, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Final, cast

from aerostudy.core.errors import ConfigError

_log = logging.getLogger(__name__)

LANGUAGES: Final = ("fr", "en")
THEMES: Final = ("system", "light", "dark")
SCHEMA_VERSION: Final = 1


def _choices(*values: str) -> dict[str, Any]:
    return {"choices": values}


def _bounds(minimum: int, maximum: int) -> dict[str, Any]:
    return {"min": minimum, "max": maximum}


def _max_len(length: int) -> dict[str, Any]:
    return {"max_len": length}


@dataclass(frozen=True)
class GeneralSettings:
    language: str = field(default="fr", metadata=_choices(*LANGUAGES))
    first_name: str = field(default="", metadata=_max_len(60))
    study_year: str = field(default="", metadata=_max_len(60))
    study_track: str = field(default="", metadata=_max_len(60))
    first_run_done: bool = False


@dataclass(frozen=True)
class AppearanceSettings:
    theme: str = field(default="system", metadata=_choices(*THEMES))
    reduce_animations: bool = False


@dataclass(frozen=True)
class AiSettings:
    """Local AI options. Defaults match Noor's loading options (ADR-008)."""

    ollama_url: str = field(default="http://127.0.0.1:11434", metadata=_max_len(200))
    chat_model: str = field(default="", metadata=_max_len(200))
    embedding_model: str = field(default="", metadata=_max_len(200))
    num_thread: int = field(default=4, metadata=_bounds(1, 64))
    num_ctx: int = field(default=4096, metadata=_bounds(512, 131072))
    think: bool = False


@dataclass(frozen=True)
class DataSettings:
    """Database backups (settings screen section « Données et sauvegardes »)."""

    backup_interval_hours: int = field(default=24, metadata=_bounds(1, 720))
    backups_to_keep: int = field(default=10, metadata=_bounds(1, 100))
    import_max_mb: int = field(default=200, metadata=_bounds(1, 2048))  # largest file imported


@dataclass(frozen=True)
class Settings:
    general: GeneralSettings = field(default_factory=GeneralSettings)
    appearance: AppearanceSettings = field(default_factory=AppearanceSettings)
    ai: AiSettings = field(default_factory=AiSettings)
    data: DataSettings = field(default_factory=DataSettings)


SECTIONS: Final[dict[str, type[Any]]] = {
    "general": GeneralSettings,
    "appearance": AppearanceSettings,
    "ai": AiSettings,
    "data": DataSettings,
}


def _valid(value: object, expected: object, meta: dict[str, Any]) -> bool:
    if expected is bool or expected == "bool":
        return isinstance(value, bool)
    if expected is int or expected == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return False
        return meta.get("min", value) <= value <= meta.get("max", value)
    if expected is str or expected == "str":
        if not isinstance(value, str):
            return False
        if "choices" in meta and value not in meta["choices"]:
            return False
        return len(value) <= meta.get("max_len", len(value))
    return False


def _load_section(name: str, cls: type[Any], raw: object, issues: list[str]) -> Any:
    default = cls()
    if not isinstance(raw, dict):
        if raw is not None:
            issues.append(f"{name}: section is not an object, defaults used")
        return default
    data = cast(dict[str, object], raw)
    values: dict[str, Any] = {}
    known: set[str] = set()
    for f in fields(cls):
        known.add(f.name)
        if f.name not in data:
            continue
        value = data[f.name]
        if _valid(value, f.type, dict(f.metadata)):
            values[f.name] = value
        else:
            fallback = f.default if f.default is not MISSING else getattr(default, f.name)
            issues.append(f"{name}.{f.name}: invalid value {value!r}, default {fallback!r} used")
    for key in data:
        if key not in known:
            issues.append(f"{name}.{key}: unknown setting ignored")
    return replace(default, **values)


def settings_from_dict(raw: object) -> tuple[Settings, list[str]]:
    """Build settings from decoded JSON, tolerating missing and invalid values."""
    issues: list[str] = []
    if not isinstance(raw, dict):
        return Settings(), ["settings file is not a JSON object, defaults used"]
    data = cast(dict[str, object], raw)
    sections = {
        name: _load_section(name, cls, data.get(name), issues) for name, cls in SECTIONS.items()
    }
    return Settings(**sections), issues


def settings_to_dict(settings: Settings) -> dict[str, Any]:
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION}
    data.update(asdict(settings))
    return data


class ConfigStore:
    """Loads and saves :class:`Settings` in a JSON file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.issues: list[str] = []
        self.corrupted_copy: Path | None = None
        self._settings = Settings()

    @property
    def settings(self) -> Settings:
        return self._settings

    def load(self) -> Settings:
        """Read the file; a missing file gives defaults, a corrupted one is kept aside."""
        self.issues = []
        self.corrupted_copy = None
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            self._settings = Settings()
            return self._settings
        except OSError as exc:
            raise ConfigError(f"cannot read {self.path}: {exc}", path=str(self.path)) from exc
        try:
            raw: object = json.loads(text)
        except ValueError as exc:
            self.corrupted_copy = self._keep_corrupted_copy()
            self.issues.append(f"settings file unreadable ({exc}), defaults used")
            _log.warning("Unreadable settings file, copy kept at %s: %s", self.corrupted_copy, exc)
            self._settings = Settings()
            return self._settings
        self._settings, issues = settings_from_dict(raw)
        self.issues.extend(issues)
        for issue in issues:
            _log.warning("Settings: %s", issue)
        return self._settings

    def save(self, settings: Settings) -> None:
        """Write atomically: temporary file in the same folder, then replace."""
        payload = json.dumps(settings_to_dict(settings), ensure_ascii=False, indent=2) + "\n"
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(payload, encoding="utf-8")
            tmp.replace(self.path)
        except OSError as exc:
            raise ConfigError(f"cannot write {self.path}: {exc}", path=str(self.path)) from exc
        finally:
            if tmp.exists():
                tmp.unlink()
        self._settings = settings

    def update(self, settings: Settings) -> None:
        """Alias of :meth:`save`, for readability at call sites."""
        self.save(settings)

    def reset_section(self, name: str) -> Settings:
        """Restore the defaults of one section and save."""
        cls = SECTIONS.get(name)
        if cls is None:
            raise ConfigError(f"unknown settings section {name!r}", section=name)
        new = replace(self._settings, **{name: cls()})
        self.save(new)
        return new

    def _keep_corrupted_copy(self) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = self.path.with_name(f"{self.path.stem}.corrupted-{stamp}{self.path.suffix}")
        counter = 1
        while target.exists():
            target = self.path.with_name(
                f"{self.path.stem}.corrupted-{stamp}-{counter}{self.path.suffix}"
            )
            counter += 1
        try:
            self.path.replace(target)
        except OSError as exc:
            raise ConfigError(f"cannot keep corrupted settings file: {exc}") from exc
        return target
