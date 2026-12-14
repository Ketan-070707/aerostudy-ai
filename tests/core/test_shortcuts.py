import json
from pathlib import Path

import pytest

from aerostudy.core.errors import ShortcutError
from aerostudy.core.shortcuts import ACTIONS, ShortcutRegistry, normalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Ctrl+K", "Ctrl+K"),
        ("  shift + ctrl+k ", "Ctrl+Shift+K"),
        ("ctrl+,", "Ctrl+,"),
        ("f1", "F1"),
        ("escape", "Esc"),
        ("Alt+F24", "Alt+F24"),
        ("", ""),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw", ["Ctrl+", "Ctrl++", "Hyper+K", "Ctrl+Ctrl+K", "Ctrl+KK", "F25"])
def test_normalize_rejects(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize(raw)


def test_defaults_are_valid_and_unique() -> None:
    sequences = [normalize(a.default) for a in ACTIONS]
    assert len(set(sequences)) == len(sequences)


def test_change_is_saved_and_reloaded(tmp_path: Path) -> None:
    registry = ShortcutRegistry(tmp_path / "shortcuts.json")
    registry.load()
    registry.set("palette", "ctrl+shift+p")
    again = ShortcutRegistry(tmp_path / "shortcuts.json")
    again.load()
    assert again.sequence("palette") == "Ctrl+Shift+P"
    assert json.loads((tmp_path / "shortcuts.json").read_text(encoding="utf-8")) == {
        "palette": "Ctrl+Shift+P"
    }


def test_conflict_is_refused_even_with_a_reserved_action(tmp_path: Path) -> None:
    registry = ShortcutRegistry(tmp_path / "s.json")
    with pytest.raises(ShortcutError) as info:
        registry.set("palette", "Ctrl+B")
    assert info.value.message_key == "error.shortcut_conflict"
    with pytest.raises(ShortcutError):
        registry.set("palette", "Ctrl+T")  # new_tab is not bound yet but stays reserved
    assert registry.sequence("palette") == "Ctrl+K"
    assert not (tmp_path / "s.json").exists()


def test_invalid_and_disable(tmp_path: Path) -> None:
    registry = ShortcutRegistry(tmp_path / "s.json")
    with pytest.raises(ShortcutError) as info:
        registry.set("palette", "Ctrl+")
    assert info.value.message_key == "error.shortcut_invalid"
    registry.set("palette", "")
    assert registry.sequence("palette") == ""
    registry.set("help", "Ctrl+K")  # free again
    assert registry.conflict("toggle_sidebar", "ctrl+k") == "help"


def test_back_to_default_removes_override_and_reset(tmp_path: Path) -> None:
    registry = ShortcutRegistry(tmp_path / "s.json")
    registry.set("help", "F2")
    registry.set("help", "F1")
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8")) == {}
    registry.set("help", "F2")
    registry.reset()
    assert registry.sequence("help") == "F1"


def test_bad_file_entries_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text(
        json.dumps({"palette": "Ctrl+B", "help": "nonsense+", "ghost": "F5", "screen_1": 3}),
        encoding="utf-8",
    )
    registry = ShortcutRegistry(path)
    registry.load()
    assert registry.sequence("palette") == "Ctrl+K"
    assert registry.sequence("help") == "F1"
    assert len(registry.issues) == 4
    path.write_text("{broken", encoding="utf-8")
    registry.load()
    assert registry.all()["palette"] == "Ctrl+K" and registry.issues


def test_unknown_action(tmp_path: Path) -> None:
    registry = ShortcutRegistry(tmp_path / "s.json")
    with pytest.raises(KeyError):
        registry.sequence("fly")
    with pytest.raises(ShortcutError):
        registry.set("fly", "F9")
