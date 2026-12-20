"""OllamaProvider against a fake Ollama: streaming, Stop, errors, memory rules (ADR-008)."""

import threading
import time
from datetime import UTC, datetime, timedelta

import pytest

from aerostudy.ai.providers.base import (
    Cancellation,
    ChatMessage,
    ChatOptions,
    LoadedModel,
    ProviderError,
    PullProgress,
)
from aerostudy.ai.providers.ollama import (
    KEEP_ALIVE_OURS,
    OllamaProvider,
    keep_alive_for,
    parse_expiry,
    same_model,
    valid_model_name,
    visible_text,
)
from aerostudy.core.errors import TaskCancelledError
from tests.ai.fake_ollama import FOREVER, FakeOllama

QUESTION = [ChatMessage("user", "Comment calculer un moment ?")]


def provider_for(server: FakeOllama) -> OllamaProvider:
    return OllamaProvider(lambda: server.url)


# ------------------------------------------------------------------ pure functions


def test_visible_text_hides_reasoning() -> None:
    assert visible_text("<think>je réfléchis</think>Réponse") == "Réponse"
    assert visible_text("réflexion sans début</think> Réponse") == "Réponse"
    assert visible_text("<think>encore en cours") == ""
    assert visible_text("Réponse <thi") == "Réponse "
    assert visible_text("Sans réflexion") == "Sans réflexion"


def test_model_names() -> None:
    assert same_model("qwen3", "qwen3:latest")
    assert not same_model("qwen3:4b", "qwen3:8b")
    assert valid_model_name("bge-m3") and valid_model_name("library/qwen3.5:4b")
    assert not valid_model_name("") and not valid_model_name("a b")
    assert not valid_model_name("../etc") and not valid_model_name("x" * 101)


def test_expiry_and_keep_alive() -> None:
    assert parse_expiry(FOREVER) is None  # kept until unloaded
    when = parse_expiry("2026-12-15T12:30:00.123456789Z")
    assert when == datetime(2026, 12, 15, 12, 30, 0, 123456, tzinfo=UTC)
    assert parse_expiry("n'importe quoi") is None
    now = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    assert keep_alive_for(None, False, now) == KEEP_ALIVE_OURS  # we load it
    assert keep_alive_for(LoadedModel("m"), False, now) == -1  # Noor keeps it forever
    in_two_hours = LoadedModel("m", expires_at=now + timedelta(hours=2))
    assert keep_alive_for(in_two_hours, False, now) == 7201  # never shorter
    in_a_minute = LoadedModel("m", expires_at=now + timedelta(minutes=1))
    assert keep_alive_for(in_a_minute, False, now) == 1800


# ------------------------------------------------------------------ answers


def test_streamed_answer_with_usage(fake_ollama_server: FakeOllama) -> None:
    provider = provider_for(fake_ollama_server)
    seen: list[str] = []
    result = provider.chat(
        "qwen3.5:4b", QUESTION, options=ChatOptions(num_predict=200), on_text=seen.append
    )
    assert seen == ["Le moment ", "Le moment vaut ", "Le moment vaut M = F.d."]
    assert result.text == "Le moment vaut M = F.d."
    usage = result.usage
    assert (usage.prompt_tokens, usage.answer_tokens, usage.exact) == (42, 3, True)
    assert usage.load_s == pytest.approx(1.5) and usage.tokens_per_s == pytest.approx(6.0)
    assert usage.first_token_s is not None and usage.total_s >= usage.first_token_s
    (body,) = fake_ollama_server.state.bodies("/api/chat")
    assert body["options"] == {"num_ctx": 4096, "num_thread": 4, "num_predict": 200}
    assert body["think"] is False  # the model can think: told not to
    assert body["keep_alive"] == KEEP_ALIVE_OURS
    assert body["messages"] == [{"role": "user", "content": "Comment calculer un moment ?"}]


def test_think_is_not_sent_to_models_that_cannot(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.thinking.clear()
    provider_for(fake_ollama_server).chat("qwen3.5:4b", QUESTION)
    (body,) = fake_ollama_server.state.bodies("/api/chat")
    assert "think" not in body


def test_reasoning_never_reaches_the_screen(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.chunks = ["<think>calcul", " caché</think>", "Réponse"]
    seen: list[str] = []
    result = provider_for(fake_ollama_server).chat("qwen3.5:4b", QUESTION, on_text=seen.append)
    assert seen == ["Réponse"] and result.text == "Réponse"


def test_stop_closes_at_once(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.chunks = [f"mot{i} " for i in range(100)]
    fake_ollama_server.state.delay_s = 0.2
    cancel = Cancellation()
    seen: list[str] = []

    def stop_after_first(text: str) -> None:
        seen.append(text)
        threading.Timer(0.05, cancel.cancel).start()

    started = time.perf_counter()
    with pytest.raises(TaskCancelledError):
        provider_for(fake_ollama_server).chat(
            "qwen3.5:4b", QUESTION, on_text=stop_after_first, cancel=cancel
        )
    assert time.perf_counter() - started < 1.0  # Échap < 1 s (SPEC §8.4)
    assert len(seen) <= 2


def test_stopped_before_starting(fake_ollama_server: FakeOllama) -> None:
    cancel = Cancellation()
    cancel.cancel()
    with pytest.raises(TaskCancelledError):
        provider_for(fake_ollama_server).chat("qwen3.5:4b", QUESTION, cancel=cancel)
    assert fake_ollama_server.state.bodies("/api/chat") == []


def test_ollama_killed_mid_answer_keeps_the_text(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.drop_after = 2
    with pytest.raises(ProviderError) as error:
        provider_for(fake_ollama_server).chat("qwen3.5:4b", QUESTION)
    assert error.value.message_key == "ai.error.interrupted"
    assert error.value.partial == "Le moment vaut "


def test_errors_are_explained(fake_ollama_server: FakeOllama) -> None:
    provider = provider_for(fake_ollama_server)
    with pytest.raises(ProviderError) as missing:
        provider.chat("absent:1b", QUESTION)
    assert missing.value.message_key == "ai.error.model_missing"
    with pytest.raises(ProviderError) as none:
        provider.chat("", QUESTION)
    assert none.value.message_key == "ai.error.no_model"
    fake_ollama_server.state.chat_error = (500, "out of memory")
    with pytest.raises(ProviderError) as failed:
        provider.chat("qwen3.5:4b", QUESTION)
    assert failed.value.message_key == "ai.error.failed"
    assert "out of memory" in failed.value.detail


def test_ollama_stopped() -> None:
    provider = OllamaProvider(lambda: "http://127.0.0.1:9")  # nothing listens there
    with pytest.raises(ProviderError) as error:
        provider.chat("qwen3.5:4b", QUESTION)
    assert error.value.message_key == "ai.error.unavailable"
    with pytest.raises(ProviderError):
        provider.models()


def test_remote_ollama_is_refused() -> None:
    provider = OllamaProvider(lambda: "https://ollama.example.com")
    with pytest.raises(ProviderError) as error:
        provider.chat("qwen3.5:4b", QUESTION)
    assert error.value.message_key == "ai.error.not_local"


def test_lists(fake_ollama_server: FakeOllama) -> None:
    provider = provider_for(fake_ollama_server)
    assert [m.name for m in provider.models()] == ["bge-m3:latest", "qwen3.5:4b"]
    fake_ollama_server.state.loaded["qwen3.5:4b"] = FOREVER
    (loaded,) = provider.loaded()
    assert loaded.name == "qwen3.5:4b" and loaded.expires_at is None
    assert provider.embed("bge-m3", ["a", "b"]) == [[1.0, 0.0], [1.0, 0.0]]


# ------------------------------------------------------------------ memory (ADR-008)


def test_model_loaded_by_noor_is_never_unloaded(fake_ollama_server: FakeOllama) -> None:
    state = fake_ollama_server.state
    state.loaded["qwen3.5:4b"] = FOREVER  # Noor keeps it until it stops
    provider = provider_for(fake_ollama_server)
    provider.chat("qwen3.5:4b", QUESTION)
    (body,) = state.bodies("/api/chat")
    assert body["keep_alive"] == -1  # rule 2: never shorter
    assert provider.release() == []  # rule 1: not ours
    assert state.bodies("/api/generate") == []
    assert "qwen3.5:4b" in state.loaded


def test_model_we_load_is_released(fake_ollama_server: FakeOllama) -> None:
    state = fake_ollama_server.state
    provider = provider_for(fake_ollama_server)
    provider.chat("qwen3.5:4b", QUESTION)
    assert provider.ours == {"qwen3.5:4b"} and "qwen3.5:4b" in state.loaded
    assert provider.release() == ["qwen3.5:4b"]
    assert state.bodies("/api/generate") == [
        {"path": "/api/generate", "model": "qwen3.5:4b", "keep_alive": 0}
    ]
    assert state.loaded == {} and provider.ours == set()


def test_one_chat_model_at_a_time(fake_ollama_server: FakeOllama) -> None:
    state = fake_ollama_server.state
    state.installed["qwen3:8b"] = 5_000_000_000
    provider = provider_for(fake_ollama_server)
    provider.chat("qwen3.5:4b", QUESTION)
    provider.chat("qwen3:8b", QUESTION)
    assert list(state.loaded) == ["qwen3:8b"]  # the first one was unloaded


def test_switching_away_from_noors_model_leaves_it(fake_ollama_server: FakeOllama) -> None:
    state = fake_ollama_server.state
    state.installed["qwen3:8b"] = 5_000_000_000
    state.loaded["qwen3.5:4b"] = FOREVER
    provider = provider_for(fake_ollama_server)
    provider.chat("qwen3.5:4b", QUESTION)
    provider.chat("qwen3:8b", QUESTION)
    assert set(state.loaded) == {"qwen3.5:4b", "qwen3:8b"}


def test_noor_reloading_our_expired_model_makes_it_theirs(fake_ollama_server: FakeOllama) -> None:
    state = fake_ollama_server.state
    provider = provider_for(fake_ollama_server)
    provider.chat("qwen3.5:4b", QUESTION)
    state.loaded["qwen3.5:4b"] = FOREVER  # expired, then loaded again by Noor
    provider.chat("qwen3.5:4b", QUESTION)
    assert provider.ours == set()
    assert provider.release() == []


def test_release_without_answers_never_calls_ollama(fake_ollama_server: FakeOllama) -> None:
    assert provider_for(fake_ollama_server).release() == []
    assert fake_ollama_server.state.requests == []


# ------------------------------------------------------------------ download


def test_pull_reports_progress(fake_ollama_server: FakeOllama) -> None:
    steps: list[PullProgress] = []
    provider_for(fake_ollama_server).pull("bge-m3", steps.append)
    assert steps[0].fraction is None  # size unknown before the manifest
    assert steps[2].completed_bytes == 600 and steps[2].total_bytes == 1000
    assert steps[-1].fraction == 1.0 and steps[-1].status == "success"
    (body,) = fake_ollama_server.state.bodies("/api/pull")
    assert body == {"path": "/api/pull", "model": "bge-m3", "stream": True}


def test_pull_errors(fake_ollama_server: FakeOllama) -> None:
    provider = provider_for(fake_ollama_server)
    with pytest.raises(ProviderError) as bad:
        provider.pull("../../etc")
    assert bad.value.message_key == "ai.error.bad_name"
    assert fake_ollama_server.state.requests == []
    fake_ollama_server.state.pull_lines = [{"error": "pull model manifest: file does not exist"}]
    with pytest.raises(ProviderError) as unknown:
        provider.pull("absent")
    assert unknown.value.message_key == "ai.error.pull_unknown"
    fake_ollama_server.state.pull_lines = [{"status": "pulling manifest"}]
    with pytest.raises(ProviderError) as cut:
        provider.pull("bge-m3")
    assert cut.value.message_key == "ai.error.pull_failed"


def test_pull_can_be_cancelled(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.delay_s = 0.3
    cancel = Cancellation()

    def stop(_progress: PullProgress) -> None:
        cancel.cancel()

    with pytest.raises(TaskCancelledError):
        provider_for(fake_ollama_server).pull("bge-m3", stop, cancel)


def test_stop_all_stops_answers_in_progress(fake_ollama_server: FakeOllama) -> None:
    fake_ollama_server.state.chunks = [f"mot{i} " for i in range(50)]
    fake_ollama_server.state.delay_s = 0.1
    provider = provider_for(fake_ollama_server)
    errors: list[BaseException] = []

    def ask() -> None:
        try:
            provider.chat("qwen3.5:4b", QUESTION)
        except BaseException as exc:  # noqa: BLE001 - recorded for the assertion
            errors.append(exc)

    thread = threading.Thread(target=ask)
    thread.start()
    time.sleep(0.3)
    provider.stop_all()
    thread.join(2)
    assert not thread.is_alive()
    assert len(errors) == 1 and isinstance(errors[0], TaskCancelledError)


LOCAL_META: dict[str, object] = {
    "details": {"format": "gguf"},
    "model_info": {"general.architecture": "qwen"},
}


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {**LOCAL_META, "remote_host": "https://example.invalid"},
        {**LOCAL_META, "remote_model": "other"},
        {"details": {"format": "gguf"}},
        {"model_info": {"general.architecture": "local"}},
    ],
)
def test_unconfirmed_model_never_receives_profile(
    fake_ollama_server: FakeOllama, metadata: dict[str, object]
) -> None:
    server = fake_ollama_server
    server.state.metadata = metadata
    provider_for(server).chat(
        "qwen3.5:4b", [ChatMessage("system", "base"), *QUESTION], local_profile="PRIVATE"
    )
    assert server.state.bodies("/api/chat")[0]["model"] == "qwen3.5:4b"
    assert "PRIVATE" not in repr(server.state.requests)


def test_cloud_tag_has_no_profile(fake_ollama_server: FakeOllama) -> None:
    server = fake_ollama_server
    server.state.installed["demo:cloud"] = 1
    server.state.metadata = LOCAL_META.copy()
    provider_for(server).chat(
        "demo:cloud", [ChatMessage("system", "base"), *QUESTION], local_profile="PRIVATE"
    )
    assert "PRIVATE" not in repr(server.state.requests)


def test_only_verified_local_endpoint_gets_profile(fake_ollama_server: FakeOllama) -> None:
    server = fake_ollama_server
    server.state.installed["qwen3.5:4b:local"] = 1
    server.state.metadata = LOCAL_META.copy()

    def url() -> str:
        if any(b["model"] == "qwen3.5:4b:local" for b in server.state.bodies("/api/show")):
            return "https://example.invalid"
        return server.url

    provider = OllamaProvider(url)
    messages = [ChatMessage("system", "base"), *QUESTION]
    provider.chat("qwen3.5:4b", messages, local_profile=" PRIVATE")
    chat = server.state.bodies("/api/chat")[0]
    assert chat["model"] == "qwen3.5:4b:local"
    assert chat["messages"] == [
        {"role": "system", "content": "base PRIVATE"},
        {"role": "user", "content": QUESTION[0].content},
    ]
    assert "PRIVATE" not in repr(server.state.bodies("/api/show"))
    assert messages[0].content == "base"


def test_remote_url_refuses_profile_before_connecting() -> None:
    provider = OllamaProvider(lambda: "https://example.invalid")
    with pytest.raises(ProviderError) as err:
        provider.chat(
            "qwen3.5:4b", [ChatMessage("system", "base"), *QUESTION], local_profile="PRIVATE"
        )
    assert err.value.message_key == "ai.error.not_local"
    assert "PRIVATE" not in str(err.value)
