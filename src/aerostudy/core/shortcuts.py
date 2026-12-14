"""Keyboard shortcuts registry (docs/SPEC.md §7.3): defaults, user changes, conflicts.

Qt-free: sequences are plain text such as ``Ctrl+Shift+K``, normalised here; the interface
turns them into ``QKeySequence``. Every action of §7.3 is declared, even those whose target
does not exist yet, so that a user change can never take a sequence a later version needs.
User changes are stored in ``shortcuts.json`` (only the differences from the defaults).
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from aerostudy.core.errors import ConfigError, ShortcutError

_log = logging.getLogger(__name__)

MODIFIERS: Final = ("Ctrl", "Alt", "Shift", "Meta")
_NAMED_KEYS: Final = {
    "esc": "Esc",
    "escape": "Esc",
    "tab": "Tab",
    "space": "Space",
    "enter": "Enter",
    "return": "Enter",
    "backspace": "Backspace",
    "del": "Del",
    "delete": "Del",
    "home": "Home",
    "end": "End",
    "pgup": "PgUp",
    "pgdown": "PgDown",
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "ins": "Ins",
}
_PUNCTUATION: Final = frozenset(",.;/\\-=[]'`")
_FUNCTION_KEY: Final = re.compile(r"^[Ff]([1-9]|1[0-9]|2[0-4])$")


@dataclass(frozen=True)
class ShortcutAction:
    action_id: str
    default: str
    label_key: str


ACTIONS: Final[tuple[ShortcutAction, ...]] = (
    ShortcutAction("palette", "Ctrl+K", "shortcut.palette"),
    ShortcutAction("toggle_sidebar", "Ctrl+B", "shortcut.toggle_sidebar"),
    *(ShortcutAction(f"screen_{i}", f"Ctrl+{i}", "shortcut.screen") for i in range(1, 10)),
    ShortcutAction("new_tab", "Ctrl+T", "shortcut.new_tab"),
    ShortcutAction("close_tab", "Ctrl+W", "shortcut.close_tab"),
    ShortcutAction("settings", "Ctrl+,", "shortcut.settings"),
    ShortcutAction("cancel_generation", "Esc", "shortcut.cancel_generation"),
    ShortcutAction("help", "F1", "shortcut.help"),
)
ACTION_IDS: Final = frozenset(a.action_id for a in ACTIONS)


def normalize(sequence: str) -> str:
    """Canonical form (``ctrl + shift+k`` → ``Ctrl+Shift+K``); ``""`` means disabled.

    Raises :class:`ValueError` for anything that is not modifiers + exactly one key.
    """
    text = sequence.strip()
    if not text:
        return ""
    # "Ctrl++" would be ambiguous; "+" as a key is not supported.
    parts = [p.strip() for p in text.split("+")]
    if any(not p for p in parts):
        raise ValueError(f"invalid shortcut {sequence!r}")
    *mods, key = parts
    canonical_mods: list[str] = []
    for mod in mods:
        match = next((m for m in MODIFIERS if m.lower() == mod.lower()), None)
        if match is None or match in canonical_mods:
            raise ValueError(f"invalid modifier in {sequence!r}")
        canonical_mods.append(match)
    ordered = [m for m in MODIFIERS if m in canonical_mods]
    return "+".join([*ordered, _normalize_key(key, sequence)])


def _normalize_key(key: str, sequence: str) -> str:
    if len(key) == 1 and (key.isalnum() or key in _PUNCTUATION):
        return key.upper()
    if _FUNCTION_KEY.match(key):
        return key.upper()
    named = _NAMED_KEYS.get(key.lower())
    if named is None:
        raise ValueError(f"unknown key in {sequence!r}")
    return named


class ShortcutRegistry:
    """Current sequence of every action; changes are validated and saved at once."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.issues: list[str] = []
        self._overrides: dict[str, str] = {}

    def load(self) -> None:
        """Read user changes; invalid or conflicting entries are ignored (and reported)."""
        self.issues = []
        self._overrides = {}
        try:
            raw: object = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as exc:
            self.issues.append(f"shortcuts file unreadable ({exc}), defaults used")
            _log.warning("Unreadable shortcuts file %s: %s", self.path, exc)
            return
        if not isinstance(raw, dict):
            self.issues.append("shortcuts file is not a JSON object, defaults used")
            return
        for action_id, value in cast(dict[str, object], raw).items():
            if action_id not in ACTION_IDS or not isinstance(value, str):
                self.issues.append(f"{action_id}: ignored")
                continue
            try:
                self._check(action_id, value)
            except (ValueError, ShortcutError) as exc:
                self.issues.append(f"{action_id}: {exc}")
                continue
            self._overrides[action_id] = normalize(value)
        for issue in self.issues:
            _log.warning("Shortcuts: %s", issue)

    def sequence(self, action_id: str) -> str:
        if action_id not in ACTION_IDS:
            raise KeyError(action_id)
        if action_id in self._overrides:
            return self._overrides[action_id]
        return normalize(next(a.default for a in ACTIONS if a.action_id == action_id))

    def all(self) -> dict[str, str]:
        return {a.action_id: self.sequence(a.action_id) for a in ACTIONS}

    def conflict(self, action_id: str, sequence: str) -> str | None:
        """The other action already using ``sequence``, if any."""
        target = normalize(sequence)
        if not target:
            return None
        for other, current in self.all().items():
            if other != action_id and current == target:
                return other
        return None

    def _check(self, action_id: str, sequence: str) -> None:
        if action_id not in ACTION_IDS:
            raise ShortcutError(f"unknown action {action_id!r}")
        try:
            normalize(sequence)
        except ValueError as exc:
            raise ShortcutError(str(exc), message_key="error.shortcut_invalid") from exc
        other = self.conflict(action_id, sequence)
        if other is not None:
            raise ShortcutError(
                f"{sequence!r} already used by {other}",
                message_key="error.shortcut_conflict",
            )

    def set(self, action_id: str, sequence: str) -> None:
        """Change (or disable with ``""``) a shortcut; refused if invalid or already used."""
        self._check(action_id, sequence)
        default = normalize(next(a.default for a in ACTIONS if a.action_id == action_id))
        value = normalize(sequence)
        if value == default:
            self._overrides.pop(action_id, None)
        else:
            self._overrides[action_id] = value
        self._save()

    def reset(self) -> None:
        self._overrides = {}
        self._save()

    def _save(self) -> None:
        payload = json.dumps(self._overrides, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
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
