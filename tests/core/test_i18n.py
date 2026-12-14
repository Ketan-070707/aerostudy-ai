import ast
import json
from pathlib import Path

import pytest

from aerostudy.core import errors, i18n
from aerostudy.core.errors import AeroStudyError, I18nError
from aerostudy.core.i18n import Translator

SRC = Path(__file__).resolve().parents[2] / "src" / "aerostudy"


@pytest.fixture(scope="module")
def catalogues() -> dict[str, dict[str, str]]:
    return {lang: i18n.load_catalogue(lang) for lang in i18n.SUPPORTED_LANGUAGES}


def test_fr_and_en_have_the_same_keys(catalogues: dict[str, dict[str, str]]) -> None:
    assert set(catalogues["fr"]) == set(catalogues["en"])


def test_same_placeholders_in_every_language(catalogues: dict[str, dict[str, str]]) -> None:
    for key, text in catalogues["fr"].items():
        assert i18n.placeholders(text) == i18n.placeholders(catalogues["en"][key]), key


def test_no_empty_message(catalogues: dict[str, dict[str, str]]) -> None:
    for lang, cat in catalogues.items():
        for key, text in cat.items():
            assert text.strip(), f"{lang}:{key}"


def test_every_error_class_has_a_message(catalogues: dict[str, dict[str, str]]) -> None:
    classes = [
        obj
        for obj in vars(errors).values()
        if isinstance(obj, type) and issubclass(obj, AeroStudyError)
    ]
    assert len(classes) >= 5
    for cls in classes:
        assert cls.default_message_key in catalogues["fr"], cls.__name__


def test_keys_used_in_source_exist(catalogues: dict[str, dict[str, str]]) -> None:
    """Every literal passed as ``message_key=`` or to ``.t(...)`` must exist."""
    used: set[str] = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "t" and node.args:
                first = node.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    used.add(first.value)
            for kw in node.keywords:
                if (
                    kw.arg == "message_key"
                    and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)
                ):
                    used.add(kw.value.value)
    missing = used - set(catalogues["fr"])
    assert not missing


def test_translate_with_parameters() -> None:
    fr = Translator("fr")
    en = Translator("en")
    assert "« C:\\x »" in fr.t("error.paths", path="C:\\x")
    assert '"C:\\x"' in en.t("error.paths", path="C:\\x")


def test_missing_key_returns_key_without_crash() -> None:
    assert Translator("en").t("does.not.exist") == "does.not.exist"


def test_missing_parameter_returns_raw_text() -> None:
    assert "{path}" in Translator("fr").t("error.paths")


def test_falls_back_to_french() -> None:
    cats = {"fr": {"only.fr": "Seulement en français"}, "en": {}}
    assert Translator("en", cats).t("only.fr") == "Seulement en français"


def test_unsupported_language_falls_back_to_french() -> None:
    assert Translator("de").language == "fr"


def test_error_message_uses_error_params() -> None:
    err = errors.PathError("technical detail", path="D:\\données")
    assert "D:\\données" in Translator("fr").error_message(err)


def test_invalid_catalogue_is_reported(tmp_path: Path) -> None:
    folder = tmp_path / "cats"
    folder.mkdir()
    (folder / "fr.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
    with pytest.raises(I18nError):
        i18n.load_catalogue("fr", folder)  # type: ignore[arg-type]
    with pytest.raises(I18nError):
        i18n.load_catalogue("en", folder)  # type: ignore[arg-type]
