"""Embeddings client: local URL only, request sent, answers checked (fake HTTP Ollama)."""

import json
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar, cast

import pytest

from aerostudy.ai.embeddings import EmbeddingError, OllamaEmbedder, parse_embeddings
from aerostudy.ai.local import is_local_url


class FakeEmbed(BaseHTTPRequestHandler):
    status: ClassVar[int] = 200
    answer: ClassVar[object] = None
    requests: ClassVar[list[dict[str, object]]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).requests.append({"path": self.path, **body})
        answer = type(self).answer
        if answer is None:
            answer = {"embeddings": [[1.0, 0.0, 0.5] for _ in body["input"]]}
        data = json.dumps(answer).encode("utf-8")
        self.send_response(type(self).status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[str]:
    FakeEmbed.status, FakeEmbed.answer, FakeEmbed.requests = 200, None, []
    httpd = HTTPServer(("127.0.0.1", 0), FakeEmbed)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_local_urls() -> None:
    assert is_local_url("http://127.0.0.1:11434")
    assert is_local_url("http://LOCALHOST:11434/")
    assert is_local_url("http://[::1]:11434")
    assert not is_local_url("http://192.168.1.20:11434")
    assert not is_local_url("https://ollama.example.com")
    assert not is_local_url("http://127.0.0.1.example.com")


def test_remote_ollama_or_no_model_is_refused() -> None:
    with pytest.raises(EmbeddingError) as remote:
        OllamaEmbedder("https://ollama.example.com", "bge-m3")
    assert remote.value.message_key == "search.semantic.not_local"
    with pytest.raises(EmbeddingError) as empty:
        OllamaEmbedder("http://127.0.0.1:11434", "")
    assert empty.value.message_key == "search.semantic.no_model"


def test_request_and_answer(server: str) -> None:
    embedder = OllamaEmbedder(server + "/", "bge-m3", num_thread=3)
    assert embedder.model == "bge-m3"
    assert embedder.embed([]) == []
    assert FakeEmbed.requests == []  # nothing sent for nothing
    vectors = embedder.embed(["moment", "x" * 10_000])
    assert vectors == [[1.0, 0.0, 0.5], [1.0, 0.0, 0.5]]
    (request,) = FakeEmbed.requests
    assert request["path"] == "/api/embed"
    assert request["model"] == "bge-m3" and request["truncate"] is True
    assert request["options"] == {"num_thread": 3}
    assert request["keep_alive"] == "2m"
    assert [len(str(t)) for t in json_list(request["input"])] == [6, 4000]  # cut


def test_missing_model_and_server_error(server: str) -> None:
    FakeEmbed.status, FakeEmbed.answer = 404, {"error": "model not found"}
    with pytest.raises(EmbeddingError) as missing:
        OllamaEmbedder(server, "absent").embed(["x"])
    assert missing.value.message_key == "search.semantic.model_missing"
    FakeEmbed.status = 500
    with pytest.raises(EmbeddingError) as failed:
        OllamaEmbedder(server, "bge-m3").embed(["x"])
    assert failed.value.message_key == "search.semantic.failed"


def test_ollama_stopped() -> None:
    with socket.socket() as probe:  # a port nobody listens on
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with pytest.raises(EmbeddingError) as stopped:
        OllamaEmbedder(f"http://127.0.0.1:{port}", "bge-m3", timeout=2).embed(["x"])
    assert stopped.value.message_key == "search.semantic.unavailable"


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"embeddings": "x"},
        {"embeddings": [[1.0]]},  # one vector for two texts
        {"embeddings": [[1.0], []]},
        {"embeddings": [[1.0], ["a"]]},
        {"embeddings": [[1.0], [True]]},
        {"embeddings": [[1.0], [1.0, 2.0]]},
    ],
)
def test_bad_answers_are_refused(payload: object) -> None:
    with pytest.raises(EmbeddingError):
        parse_embeddings(payload, 2)


def test_integers_are_accepted_as_numbers() -> None:
    assert parse_embeddings({"embeddings": [[1, 2]]}, 1) == [[1.0, 2.0]]


def json_list(value: object) -> list[object]:
    assert isinstance(value, list)
    return cast("list[object]", value)
