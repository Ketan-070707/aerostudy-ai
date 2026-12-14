"""Translations: flat JSON catalogues ``fr.json`` and ``en.json``.

Every string shown to the user goes through :meth:`Translator.t`. French is the default
and the fallback language. A missing key never crashes the interface: the key itself is
shown and a warning is logged once.
"""

from __future__ import annotations

import json
import logging
import string
from collections.abc import Mapping
from importlib import resources
from importlib.resources.abc import Traversable
from typing import Final, cast

from aerostudy.core.errors import AeroStudyError, I18nError

_log = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: Final = ("fr", "en")
FALLBACK_LANGUAGE: Final = "fr"


def catalogue_dir() -> Traversable:
    return resources.files("aerostudy").joinpath("i18n")


def load_catalogue(language: str, folder: Traversable | None = None) -> dict[str, str]:
    """Read one catalogue and check that it is a flat ``{key: text}`` object."""
    if language not in SUPPORTED_LANGUAGES:
        raise I18nError(f"unsupported language {language!r}", language=language)
    source = (folder or catalogue_dir()).joinpath(f"{language}.json")
    try:
        raw: object = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise I18nError(f"cannot read catalogue {language}: {exc}", language=language) from exc
    if not isinstance(raw, dict):
        raise I18nError(f"catalogue {language} is not a JSON object", language=language)
    data = cast(dict[object, object], raw)
    catalogue: dict[str, str] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise I18nError(f"catalogue {language}: invalid entry {key!r}", language=language)
        catalogue[key] = value
    return catalogue


def placeholders(text: str) -> set[str]:
    """Names of the ``{placeholders}`` used in a message."""
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


class Translator:
    """Looks up messages in the current language, falling back to French."""

    def __init__(
        self,
        language: str = FALLBACK_LANGUAGE,
        catalogues: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        if language not in SUPPORTED_LANGUAGES:
            _log.warning("Unsupported language %r, using %s", language, FALLBACK_LANGUAGE)
            language = FALLBACK_LANGUAGE
        self.language = language
        if catalogues is None:
            catalogues = {lang: load_catalogue(lang) for lang in SUPPORTED_LANGUAGES}
        self._catalogues = {lang: dict(cat) for lang, cat in catalogues.items()}
        self._warned: set[str] = set()

    def has(self, key: str) -> bool:
        return key in self._catalogues.get(self.language, {})

    def t(self, key: str, **params: str | int | float) -> str:
        text = self._catalogues.get(self.language, {}).get(key)
        if text is None:
            text = self._catalogues.get(FALLBACK_LANGUAGE, {}).get(key)
            self._warn_once(key, f"missing in {self.language}")
        if text is None:
            return key
        try:
            return text.format(**params)
        except (KeyError, IndexError, ValueError) as exc:
            self._warn_once(key, f"bad parameters ({exc!r})")
            return text

    def error_message(self, error: AeroStudyError) -> str:
        """User-facing text of an AeroStudy error."""
        return self.t(error.message_key, **error.params)

    def _warn_once(self, key: str, reason: str) -> None:
        marker = f"{key}|{reason}"
        if marker not in self._warned:
            self._warned.add(marker)
            _log.warning("Translation key %r: %s", key, reason)
