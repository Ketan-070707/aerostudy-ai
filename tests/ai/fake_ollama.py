"""A fake Ollama HTTP server for tests: models, memory, streamed answers, downloads.

Adapted from noor-local (tests/test_local.py, class FakeOllama), MIT, same author, as planned
in ADR-007: moved to a pytest fixture, with ``/api/embed``, ``/api/ps`` and memory rules.
Tests never call a real Ollama.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import cast

FOREVER = "2318-01-01T00:00:00.000000000+01:00"  # how Ollama writes « kept until unloaded »


@dataclass
class FakeState:
    installed: dict[str, int] = field(
        default_factory=lambda: {"qwen3.5:4b": 3_300_000_000, "bge-m3:latest": 1_160_000_000}
    )
    loaded: dict[str, str] = field(default_factory=dict[str, str])  # name -> expires_at
    thinking: set[str] = field(default_factory=lambda: {"qwen3.5:4b"})
    chunks: list[str] = field(default_factory=lambda: ["Le moment ", "vaut ", "M = F.d."])
    metadata: dict[str, object] = field(default_factory=dict[str, object])
    delay_s: float = 0.0  # between chunks
    drop_after: int | None = None  # close the connection after this many chunks
    chat_error: tuple[int, str] | None = None  # HTTP status and message
    pull_lines: list[dict[str, object]] = field(
        default_factory=lambda: [
            {"status": "pulling manifest"},
            {"status": "pulling a", "digest": "sha256:a", "total": 1000, "completed": 0},
            {"status": "pulling a", "digest": "sha256:a", "total": 1000, "completed": 600},
            {"status": "pulling b", "digest": "sha256:b", "total": 500, "completed": 500},
            {"status": "pulling a", "digest": "sha256:a", "total": 1000, "completed": 1000},
            {"status": "success"},
        ]
    )
    requests: list[dict[str, object]] = field(default_factory=list[dict[str, object]])
    lock: threading.Lock = field(default_factory=threading.Lock)

    def paths(self) -> list[str]:
        return [str(r["path"]) for r in self.requests]

    def bodies(self, path: str) -> list[dict[str, object]]:
        return [r for r in self.requests if r["path"] == path]


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        pass

    @property
    def state(self) -> FakeState:
        return cast("_Server", self.server).state

    def _record(self, body: dict[str, object]) -> None:
        with self.state.lock:
            self.state.requests.append({"path": self.path, **body})

    def _json(self, payload: object, status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._record({})
        if self.path == "/api/tags":
            models = [{"name": n, "size": s} for n, s in self.state.installed.items()]
            self._json({"models": models})
        elif self.path == "/api/ps":
            models = [
                {"name": n, "model": n, "size": 1000, "expires_at": e}
                for n, e in self.state.loaded.items()
            ]
            self._json({"models": models})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = cast("dict[str, object]", json.loads(self.rfile.read(length).decode("utf-8")))
        self._record(body)
        model = str(body.get("model", ""))
        if self.path == "/api/show":
            caps = ["completion"] + (["thinking"] if model in self.state.thinking else [])
            self._json({"capabilities": caps, **self.state.metadata})
        elif self.path == "/api/generate":
            if body.get("keep_alive") == 0:
                self.state.loaded.pop(model, None)
            self._json({"done": True})
        elif self.path == "/api/chat":
            self._chat(model, body)
        elif self.path == "/api/pull":
            self._stream(self.state.pull_lines)
        elif self.path == "/api/embed":
            texts = cast("list[object]", body.get("input", []))
            self._json({"embeddings": [[1.0, 0.0] for _ in texts]})
        else:
            self._json({"error": "not found"}, 404)

    def _chat(self, model: str, body: dict[str, object]) -> None:
        if self.state.chat_error is not None:
            status, message = self.state.chat_error
            self._json({"error": message}, status)
            return
        if model not in self.state.installed and f"{model}:latest" not in self.state.installed:
            self._json({"error": f"model '{model}' not found"}, 404)
            return
        keep = body.get("keep_alive")
        self.state.loaded[model] = FOREVER if keep == -1 else "2026-12-15T12:30:00.123456789Z"
        lines: list[dict[str, object]] = [
            {"message": {"role": "assistant", "content": c}, "done": False}
            for c in self.state.chunks
        ]
        lines.append(
            {
                "message": {"role": "assistant", "content": ""},
                "done": True,
                "prompt_eval_count": 42,
                "eval_count": len(self.state.chunks),
                "load_duration": 1_500_000_000,
                "eval_duration": 500_000_000,
            }
        )
        self._stream(lines, self.state.drop_after)

    def _stream(self, lines: list[dict[str, object]], drop_after: int | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        try:
            for number, line in enumerate(lines):
                if drop_after is not None and number >= drop_after:
                    self.close_connection = True
                    self.wfile.flush()
                    self.connection.close()  # Ollama killed mid-answer
                    return
                data = (json.dumps(line) + "\n").encode("utf-8")
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()
                if self.state.delay_s:
                    time.sleep(self.state.delay_s)
            self.wfile.write(b"0\r\n\r\n")
        except OSError:
            pass  # the client stopped reading (Stop)


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, state: FakeState) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.state = state


@dataclass
class FakeOllama:
    url: str
    state: FakeState


def serve() -> Iterator[FakeOllama]:
    state = FakeState()
    server = _Server(state)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield FakeOllama(f"http://127.0.0.1:{server.server_address[1]}", state)
    server.shutdown()
    server.server_close()
