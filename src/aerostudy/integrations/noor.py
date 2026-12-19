"""One opt-in local listener. No credentials in URLs, logs or archived data."""

import hmac
import json
import logging
import secrets
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Event, Thread
from typing import cast

HOST = "127.0.0.1"
FILE = "noor_api.json"
type Body = dict[str, object]
type Dispatch = Callable[[str, Body], tuple[int, Body]]
_log = logging.getLogger(__name__)


def unique(fields: list[tuple[str, object]]) -> Body:
    result = dict(fields)
    if len(result) != len(fields):
        raise ValueError("Duplicate JSON key")
    return result


class _Server(HTTPServer):
    allow_reuse_address = False
    request_queue_size = 8

    def verify_request(self, request: object, client_address: tuple[str, int]) -> bool:
        return client_address[0] == HOST

    def handle_error(self, request: object, client_address: tuple[str, int]) -> None:
        _log.warning("Local API connection closed")


class LocalAPI:
    def __init__(self, directory: Path, dispatch: Dispatch, *, port: int = 0):
        self.path = directory / FILE
        self.closed = Event()
        self.token = secrets.token_urlsafe(32)
        owner = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 2

            def log_message(self, format: str, *args: object) -> None:
                # The standard request log would include arbitrary user-supplied paths.
                return

            def reply(self, status: int, data: Body) -> None:
                content = json.dumps(data, allow_nan=False).encode("ascii")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def do_POST(self) -> None:
                self.close_connection = True
                h = self.headers
                # Drain a bounded request before rejecting it. Closing with unread bytes
                # can reset the connection on Windows and lose the HTTP error response.
                lengths = h.get_all("Content-Length") or []
                if (
                    len(lengths) != 1
                    or not lengths[0].isascii()
                    or not lengths[0].isdigit()
                    or len(lengths[0]) > 4
                    or "Transfer-Encoding" in h
                ):
                    self.reply(400, {})
                    return
                length = int(lengths[0])
                raw = self.rfile.read(length)
                if (
                    owner.closed.is_set()
                    or h.get_all("Host") != [f"{HOST}:{owner.port}"]
                    or "Origin" in h
                    or "Transfer-Encoding" in h
                ):
                    self.reply(403, {})
                    return
                auth = h.get_all("Authorization") or []
                if len(auth) != 1 or not hmac.compare_digest(
                    auth[0].encode(), f"Bearer {owner.token}".encode()
                ):
                    self.reply(401, {})
                    return
                if (
                    not 1 <= length <= 4096
                    or len(raw) != length
                    or h.get_content_type() != "application/json"
                ):
                    self.reply(400, {})
                    return
                try:
                    body: object = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
                    if not isinstance(body, dict) or owner.closed.is_set():
                        raise ValueError
                    status, data = dispatch(self.path, cast(Body, body))
                except (ValueError, RecursionError):
                    self.reply(400, {})
                    return
                self.reply(status, data)

        self.server = _Server((HOST, port), Handler)
        self.server.timeout = 0.1
        self.port = int(self.server.server_address[1])
        self.thread = Thread(target=self._serve, daemon=True, name="AeroStudy-Noor")
        try:
            with self.path.open("x", encoding="utf8") as file:
                json.dump({"port": self.port, "token": self.token}, file)
            self.thread.start()
        except (OSError, RuntimeError):
            self.server.server_close()
            raise

    def _serve(self) -> None:
        with self.server:
            while not self.closed.is_set():
                self.server.handle_request()

    def close(self) -> None:
        if self.closed.is_set():
            return
        self.closed.set()
        try:
            if json.loads(self.path.read_text(encoding="utf8")) == {
                "port": self.port,
                "token": self.token,
            }:
                self.path.unlink()
        except (OSError, ValueError):
            _log.warning("Could not remove local API discovery file")
