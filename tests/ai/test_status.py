"""Ollama status check against a local fake HTTP server (never a real Ollama)."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest

from aerostudy.ai.status import AiState, check_ollama, classify, parse_tags


class FakeOllama(BaseHTTPRequestHandler):
    body: ClassVar[bytes] = b'{"models": []}'
    paths: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        type(self).paths.append(self.path)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(type(self).body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[str]:
    FakeOllama.paths = []
    httpd = HTTPServer(("127.0.0.1", 0), FakeOllama)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def serve(models: object) -> None:
    FakeOllama.body = json.dumps({"models": models}).encode()


def test_active(server: str) -> None:
    serve([{"name": "qwen3:8b"}, {"name": "qwen3-embedding:0.6b"}])
    status = check_ollama(server)
    assert status.state is AiState.ACTIVE
    assert status.models == ("qwen3-embedding:0.6b", "qwen3:8b")
    assert FakeOllama.paths == ["/api/tags"]  # only lists models, never loads one


def test_running_without_model(server: str) -> None:
    serve([])
    assert check_ollama(server).state is AiState.NO_MODEL


def test_configured_model_missing(server: str) -> None:
    serve([{"name": "llama3:8b"}])
    status = check_ollama(server, configured_model="qwen3:8b")
    assert status.state is AiState.MODEL_MISSING and status.model == "qwen3:8b"


def test_latest_tag_is_implicit(server: str) -> None:
    serve([{"name": "qwen3:latest"}])
    assert check_ollama(server, configured_model="qwen3").state is AiState.ACTIVE


def test_stopped_ollama() -> None:
    # Port 9 (discard) on localhost: nothing listens, the connection is refused at once.
    assert check_ollama("http://127.0.0.1:9", timeout=0.5).state is AiState.UNAVAILABLE


@pytest.mark.parametrize("url", ["", "ftp://127.0.0.1:11434", "file:///C:/Windows", "nonsense"])
def test_invalid_url_is_unavailable(url: str) -> None:
    assert check_ollama(url).state is AiState.UNAVAILABLE


def test_garbage_answer_is_unavailable(server: str) -> None:
    FakeOllama.body = b"<html>not ollama</html>"
    assert check_ollama(server).state is AiState.UNAVAILABLE


def test_parse_tags_skips_malformed_entries() -> None:
    assert parse_tags({"models": [{"name": "a"}, {"nom": "b"}, "c", {"name": ""}]}) == ("a",)
    with pytest.raises(ValueError):
        parse_tags([])
    with pytest.raises(ValueError):
        parse_tags({"models": "x"})


def test_classify() -> None:
    assert classify((), "").state is AiState.NO_MODEL
    assert classify(("a:1",), "").state is AiState.ACTIVE
