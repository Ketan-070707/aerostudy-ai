import pytest
from PySide6.QtWidgets import QLabel

from aerostudy.ai.status import AiState, AiStatus
from aerostudy.core.i18n import Translator, load_catalogue
from aerostudy.ui.components import AI_TONES, Card, ScreenHeader, ai_badge_text, set_tone
from aerostudy.ui.screens import GROUPS, SCREENS
from tests.ui.conftest import Ui


@pytest.mark.parametrize("language", ["fr", "en"])
def test_dynamic_keys_exist(language: str) -> None:
    """Keys built at run time (badge states, groups, screens) exist in both languages."""
    catalogue = load_catalogue(language)
    keys = [f"ai.badge.{s.value}" for s in AiState] + [f"ai.tooltip.{s.value}" for s in AiState]
    keys += [f"nav.group.{g}" for g in GROUPS] + [s.label_key for s in SCREENS]
    assert [k for k in keys if k not in catalogue] == []


def test_every_state_has_a_tone() -> None:
    assert set(AI_TONES) == set(AiState)


@pytest.mark.parametrize("language", ["fr", "en"])
def test_badge_texts_have_no_leftover_placeholder(language: str) -> None:
    tr = Translator(language)
    for state in AiState:
        text, _tone, tip = ai_badge_text(tr, AiStatus(state, ("m",), "m"), "http://127.0.0.1:11434")
        assert "{" not in text + tip


def test_set_tone_validates(ui: Ui) -> None:
    label = QLabel()
    set_tone(label, "success")
    assert label.property("tone") == "success"
    with pytest.raises(ValueError):
        set_tone(label, "rainbow")


def test_card_and_header(ui: Ui) -> None:
    card = Card("Titre")
    assert card.title_label is not None and card.title_label.text() == "Titre"
    assert Card().title_label is None
    header = ScreenHeader()
    header.set_texts("Titre", "")
    assert header.subtitle.isHidden()
