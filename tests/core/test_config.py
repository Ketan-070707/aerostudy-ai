import json
from dataclasses import replace
from pathlib import Path

import pytest

from aerostudy.core.config import (
    AiSettings,
    AppearanceSettings,
    ConfigStore,
    GeneralSettings,
    Settings,
    settings_from_dict,
)
from aerostudy.core.errors import ConfigError


@pytest.fixture
def store(isolated_data_dir: Path) -> ConfigStore:
    return ConfigStore(isolated_data_dir / "settings.json")


def test_missing_file_gives_defaults(store: ConfigStore) -> None:
    assert store.load() == Settings()
    assert store.issues == []
    assert not store.path.exists()


def test_defaults_match_noor_loading_options() -> None:
    ai = AiSettings()
    assert (ai.num_ctx, ai.num_thread, ai.think) == (4096, 4, False)
    assert ai.chat_model == ""  # never a hard-coded model name


def test_round_trip_keeps_accents(store: ConfigStore) -> None:
    settings = Settings(
        general=GeneralSettings(language="en", first_name="Kétan", study_year="Aéro 2"),
        appearance=AppearanceSettings(theme="dark", reduce_animations=True),
    )
    store.save(settings)
    assert "Kétan" in store.path.read_text(encoding="utf-8")
    assert ConfigStore(store.path).load() == settings


def test_save_is_atomic_and_leaves_no_temp_file(store: ConfigStore) -> None:
    store.save(Settings())
    assert [p.name for p in store.path.parent.iterdir()] == ["settings.json"]
    assert json.loads(store.path.read_text(encoding="utf-8"))["schema_version"] == 1


def test_corrupted_file_is_kept_aside(store: ConfigStore) -> None:
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == Settings()
    assert store.corrupted_copy is not None
    assert store.corrupted_copy.read_text(encoding="utf-8") == "{not json"
    assert not store.path.exists()
    assert store.issues


def test_two_corruptions_never_overwrite_each_other(store: ConfigStore) -> None:
    for content in ("{a", "{b"):
        store.path.write_text(content, encoding="utf-8")
        store.load()
    copies = sorted(store.path.parent.glob("settings.corrupted-*.json"))
    assert sorted(c.read_text(encoding="utf-8") for c in copies) == ["{a", "{b"]


@pytest.mark.parametrize(
    ("raw", "field_path"),
    [
        ({"general": {"language": "de"}}, "general.language"),
        ({"appearance": {"theme": "pink"}}, "appearance.theme"),
        ({"ai": {"num_thread": 0}}, "ai.num_thread"),
        ({"ai": {"num_ctx": "4096"}}, "ai.num_ctx"),
        ({"ai": {"think": 1}}, "ai.think"),
        ({"ai": {"num_thread": True}}, "ai.num_thread"),
        ({"general": {"first_name": "x" * 61}}, "general.first_name"),
    ],
)
def test_invalid_value_falls_back_to_default(raw: object, field_path: str) -> None:
    settings, issues = settings_from_dict(raw)
    assert settings == Settings()
    assert any(issue.startswith(field_path) for issue in issues)


def test_valid_values_are_kept_and_unknown_reported() -> None:
    settings, issues = settings_from_dict(
        {"ai": {"chat_model": "qwen3.5:4b", "num_ctx": 8192, "colour": "red"}, "extra": 1}
    )
    assert settings.ai.chat_model == "qwen3.5:4b"
    assert settings.ai.num_ctx == 8192
    assert issues == ["ai.colour: unknown setting ignored"]


def test_non_object_json_gives_defaults() -> None:
    settings, issues = settings_from_dict([1, 2])
    assert settings == Settings()
    assert issues


def test_reset_section_only_touches_that_section(store: ConfigStore) -> None:
    custom = Settings(
        general=GeneralSettings(first_name="Ketan"),
        appearance=AppearanceSettings(theme="dark"),
    )
    store.save(custom)
    result = store.reset_section("appearance")
    assert result.appearance == AppearanceSettings()
    assert result.general.first_name == "Ketan"
    assert ConfigStore(store.path).load() == result


def test_reset_unknown_section_raises(store: ConfigStore) -> None:
    with pytest.raises(ConfigError):
        store.reset_section("nope")


def test_settings_are_immutable() -> None:
    settings = Settings()
    updated = replace(settings, appearance=replace(settings.appearance, theme="light"))
    assert settings.appearance.theme == "system"
    assert updated.appearance.theme == "light"
