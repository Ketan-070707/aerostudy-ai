"""Assistant screen: questions, streamed answers, sources, Stop and errors (fake provider)."""

import threading
from itertools import pairwise

import pytest
from pytestqt.qtbot import QtBot

from aerostudy.ai.providers.base import ProviderError
from aerostudy.core.config import AiSettings
from aerostudy.ui.screens.assistant import AssistantScreen
from aerostudy.ui.search_controller import EmbedderFactory
from tests.ai.fake_provider import FakeProvider
from tests.rag.conftest import FakeEmbedder
from tests.ui.conftest import Ui
from tests.ui.test_search import indexed


@pytest.fixture
def embedder_factory() -> EmbedderFactory:
    def factory(_settings: AiSettings) -> FakeEmbedder:
        return FakeEmbedder()

    return factory


@pytest.fixture
def provider(ui: Ui) -> FakeProvider:
    fake = FakeProvider(chunks=["Le moment vaut M = F.d [1]", " (voir aussi [8])."])
    ui.services.ollama = fake
    assert ui.ctx.settings.update_section("ai", chat_model="qwen3.5:4b")
    return fake


def assistant_of(ui: Ui) -> AssistantScreen:
    ui.window.show_screen("assistant")
    screen = ui.window.screens["assistant"]
    assert isinstance(screen, AssistantScreen)
    return screen


def test_toolbar_does_not_overlap_at_minimum_width(ui: Ui, qtbot: QtBot) -> None:
    ui.window.resize(1024, 640)
    ui.window.show()
    screen = assistant_of(ui)
    qtbot.waitExposed(ui.window)
    fields = [screen.history, screen.new_button, screen.delete_button, screen.scope, screen.mode]
    for left, right in pairwise(fields):
        assert left.geometry().right() < right.geometry().left()


def ready(ui: Ui, qtbot: QtBot) -> AssistantScreen:
    indexed(ui, qtbot, "cm_mecanique_solide.pdf", "cours_centre_gravite.pdf")
    return assistant_of(ui)


def ask_and_wait(screen: AssistantScreen, qtbot: QtBot, question: str) -> None:
    screen.question.setText(question)
    assert screen.send()
    qtbot.waitUntil(lambda: not screen.busy, timeout=20_000)


def test_without_documents_the_empty_state_is_shown(ui: Ui) -> None:
    screen = assistant_of(ui)
    assert screen.content.currentWidget() is screen.empty
    assert ui.window.header.title.text() == "Assistant"
    assert screen.empty.title_label.text() == "Importe ton premier cours"


def test_without_chat_model_nothing_is_asked(ui: Ui, qtbot: QtBot) -> None:
    fake = FakeProvider()
    ui.services.ollama = fake
    screen = ready(ui, qtbot)
    screen.question.setText("Moment d'une force ?")
    assert not screen.send()
    assert screen.status.text() == "Aucun modèle de discussion n'est choisi."
    assert fake.calls == [] and screen.question.text() == "Moment d'une force ?"


def test_answer_with_sources_that_open_the_page(
    ui: Ui, qtbot: QtBot, provider: FakeProvider
) -> None:
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    user, answer = screen.messages
    assert user.role == "user" and answer.role == "assistant"
    assert answer.body.toPlainText() == "Le moment vaut M = F.d [1] (voir aussi)."
    assert answer.warnings.text() == "1 référence(s) inventée(s) par le modèle retirée(s)."
    ((citation, chip),) = answer.chip_buttons
    assert chip.text().startswith("[1] ")  # type: ignore[attr-defined]
    assert screen.open_citation(citation)
    assert screen.preview.isVisibleTo(screen)
    assert screen.preview_title.text() != "Cours"
    assert screen.history.count() == 2  # « Nouvelle conversation » and this one
    assert screen.history.currentText() == "Comment calculer le moment d'une force ?"


def test_conversation_is_reopened_from_history(
    ui: Ui, qtbot: QtBot, provider: FakeProvider
) -> None:
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    screen.new_conversation()
    assert screen.messages == [] and screen.intro.isVisibleTo(screen)
    screen.open_conversation(screen.history.itemData(1))
    assert [m.role for m in screen.messages] == ["user", "assistant"]
    assert len(screen.messages[1].chip_buttons) == 1


def test_question_outside_courses_is_not_sent(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    screen = ready(ui, qtbot)
    ui.ctx.search.embedder = lambda: None  # type: ignore[method-assign]  # keywords only
    ask_and_wait(screen, qtbot, "zzzz qqqq")
    assert provider.calls == []
    answer = screen.messages[-1]
    assert answer.body.toPlainText() == "Je n'ai pas trouvé ça dans tes cours."
    assert "le modèle n'a pas été interrogé" in answer.warnings.text()


def test_stop_keeps_the_partial_answer(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    provider.gate = threading.Event()
    screen = ready(ui, qtbot)
    screen.question.setText("Comment calculer le moment d'une force ?")
    assert screen.send()
    assert screen.stop_button.isVisibleTo(screen) and not screen.send_button.isVisibleTo(screen)
    assert ui.window.cancel_generation()  # Esc
    provider.gate.set()
    qtbot.waitUntil(lambda: not screen.busy, timeout=20_000)
    assert screen.status.text() == "Réponse arrêtée."
    assert screen.send_button.isVisibleTo(screen)
    assert not ui.window.cancel_generation()  # nothing left to stop


def test_ollama_error_is_explained_and_question_kept(
    ui: Ui, qtbot: QtBot, provider: FakeProvider
) -> None:
    provider.error = ProviderError("down", message_key="ai.error.interrupted")
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    assert screen.status.text().startswith("La réponse s'est arrêtée en cours de route")
    assert [m.role for m in screen.messages] == ["user"]


def test_explain_area_sends_the_selected_text(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    (citation, _chip) = screen.messages[1].chip_buttons[0]
    screen.open_citation(citation)
    assert screen.explain_area(0, (0.0, 0.0, 1.0, 1.0))
    qtbot.waitUntil(lambda: not screen.busy, timeout=20_000)
    _model, messages = provider.calls[-1]
    assert messages[-1].content.count('<passage n="1"') == 1
    assert "Question de l'étudiant : Explique-moi ce passage." in messages[-1].content
    assert not screen.explain_area(0, (0.0, 0.0, 0.0001, 0.0001))  # no text there
    assert screen.status.text().startswith("Pas de texte lisible")


def test_delete_conversation(
    ui: Ui, qtbot: QtBot, provider: FakeProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Moment d'une force ?")

    def yes(*_args: object) -> bool:
        return True

    monkeypatch.setattr("aerostudy.ui.screens.assistant.confirm", yes)
    screen.delete_conversation()
    assert screen.history.count() == 1 and screen.messages == []
    assert screen.assistant.conversations() == []


def test_finished_answer_draws_its_formulas(ui: Ui, qtbot: QtBot) -> None:
    from aerostudy.ui.math_view import math_available

    if not math_available():
        pytest.skip("QtWebEngine not installed")
    ui.services.ollama = FakeProvider(chunks=[r"Le moment vaut $M = F \cdot d$ [1]."])
    assert ui.ctx.settings.update_section("ai", chat_model="qwen3.5:4b")
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    answer = screen.messages[-1]
    assert answer.math is not None and not answer.body.isVisibleTo(answer)
    assert answer.math.toPlainText() == r"Le moment vaut $M = F \cdot d$ [1]."
    qtbot.waitUntil(lambda: answer.math is not None and answer.math.rendered, timeout=20_000)
    assert len(answer.chip_buttons) == 1  # the sources stay under the formulas
    ui.ctx.theme.apply("light")  # redrawn in the new colours, without error
    qtbot.waitUntil(lambda: answer.math is not None and answer.math.rendered, timeout=20_000)


def test_formulas_fall_back_to_text(ui: Ui, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    from aerostudy.ui import math_view

    monkeypatch.setattr(math_view, "_available", False)
    ui.services.ollama = FakeProvider(chunks=[r"Le moment vaut $M = F d$ [1]."])
    assert ui.ctx.settings.update_section("ai", chat_model="qwen3.5:4b")
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    answer = screen.messages[-1]
    assert answer.math is None and answer.body.isVisibleTo(answer)
    assert answer.body.toPlainText() == "Le moment vaut $M = F d$ [1]."


def test_solver_claims(ui: Ui, qtbot: QtBot, provider: FakeProvider) -> None:
    provider.chunks = ["Calcul : 2 + 3 = 5\n\n10/2 = 4\n\n5/0 = 0\n\n3^2\n\nSource [1]."]
    screen = ready(ui, qtbot)
    ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
    user, answer = screen.messages
    assert user.verifier is None
    box = answer.verifier
    assert box is not None
    assert box.combo.count() == 4
    assert box.badge.isHidden()
    box.button.click()
    qtbot.waitUntil(lambda: not box.badge.isHidden(), timeout=10000)
    assert box.badge.text() == "Vérifié"
    assert "5" in box.outcome.text()
    box.combo.setCurrentIndex(1)
    assert box.badge.isHidden()
    box.button.click()
    qtbot.waitUntil(lambda: box.task is None)
    assert box.badge.isHidden() and "5" in box.outcome.text()
    box.combo.setCurrentIndex(2)
    box.button.click()
    qtbot.waitUntil(lambda: box.task is None)
    assert box.badge.isHidden() and box.outcome.text()
    box.combo.setCurrentIndex(3)
    box.button.click()
    qtbot.waitUntil(lambda: box.task is None)
    assert box.badge.isHidden() and "9" in box.outcome.text()
    box.combo.setCurrentIndex(0)
    box.button.click()
    box.combo.setCurrentIndex(1)
    qtbot.wait(200)
    assert box.badge.isHidden()
    assert len(provider.calls) == 1


def test_solver_not_streaming(ui: Ui, qtbot: QtBot) -> None:
    from aerostudy.ui.screens.assistant import MessageView

    message = MessageView(ui.ctx, "assistant")
    qtbot.addWidget(message)
    message.set_text("1+2=3")
    assert message.verifier is None
    message.set_answer("1+2=3")
    assert message.verifier is not None
    message.verifier.button.click()
    message.set_text("1+2=9")
    assert message.verifier.isHidden()


def test_profile_reaches_only_local_system_message(ui: Ui, qtbot: QtBot) -> None:
    from datetime import UTC, datetime

    from aerostudy.ai.providers.ollama import OllamaProvider
    from aerostudy.revision.profile import Preferences
    from aerostudy.revision.training import record
    from aerostudy.ui.screens.overview import OverviewScreen
    from tests.ai.fake_ollama import serve

    server_gen = serve()
    server = next(server_gen)
    try:
        server.state.installed["qwen3.5:4b:local"] = 1
        server.state.metadata = {
            "details": {"format": "gguf"},
            "model_info": {"general.architecture": "qwen"},
        }
        ui.services.ollama = OllamaProvider(lambda: server.url)
        assert ui.ctx.settings.update_section("ai", chat_model="qwen3.5:4b")
        assert ui.window.preferences.save(Preferences("teacher", "expert"))
        record(ui.services.database.db, "rotation", "trig", datetime.now(UTC))
        overview = ui.window.screens["overview"]
        assert isinstance(overview, OverviewScreen)
        overview.training.refresh()
        screen = ready(ui, qtbot)
        ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
        request = server.state.bodies("/api/chat")[0]
        assert request["model"] == "qwen3.5:4b:local"
        assert "Niveau souhaité : avancé" in str(request["messages"])
        assert "confusion sinus/cosinus" in str(request["messages"])
        assert "Profil pédagogique local" not in repr(server.state.bodies("/api/show"))
        server.state.metadata["remote_host"] = "https://example.invalid"
        ask_and_wait(screen, qtbot, "Comment calculer le moment d'une force ?")
        second = server.state.bodies("/api/chat")[1]
        assert second["model"] == "qwen3.5:4b"
        assert "Profil pédagogique local" not in str(second["messages"])
        assert "confusion sinus/cosinus" not in str(second["messages"])
        assert "Profil pédagogique local" not in repr(
            screen.assistant.messages(screen.history.itemData(1))
        )
    finally:
        next(server_gen, None)
