"""A fake Moodle on 127.0.0.1: REST server and pluginfile.php (no real site, no real key)."""

from __future__ import annotations

import json
import threading
import urllib.parse
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "abcdef0123456789abcdef0123456789"


@dataclass
class FakeMoodle:
    """Answers like Moodle's REST server and pluginfile.php."""

    base: str = ""
    files: dict[str, bytes] = field(default_factory=dict[str, bytes])
    modified: dict[str, int] = field(default_factory=dict[str, int])
    calls: list[str] = field(default_factory=list[str])
    downloads: list[str] = field(default_factory=list[str])
    extra_items: list[dict[str, object]] = field(default_factory=list[dict[str, object]])
    error: str = ""

    def contents(self) -> list[dict[str, object]]:
        items: list[dict[str, object]] = [
            {
                "type": "file",
                "filename": name,
                "fileurl": f"{self.base}/webservice/pluginfile.php/12/mod_resource/content/1/"
                + urllib.parse.quote(name)
                + "?forcedownload=1",
                "filesize": len(data),
                "timemodified": self.modified.get(name, 1000),
            }
            for name, data in self.files.items()
        ]
        items += self.extra_items
        return [{"name": "Chapitre 1 &amp; <b>2</b>", "modules": [{"contents": items}]}]


@contextmanager
def serve() -> Generator[FakeMoodle]:
    fake = FakeMoodle()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def _send(self, body: bytes, kind: str = "application/json") -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode("ascii")))
            function = form.get("wsfunction", "")
            fake.calls.append(function)
            if fake.error or form.get("wstoken") != TOKEN:
                answer: object = {"exception": "x", "errorcode": fake.error or "invalidtoken"}
            elif function == "core_webservice_get_site_info":
                answer = {"userid": 7, "fullname": "Étudiant Fictif", "sitename": "Fake"}
            elif function == "core_enrol_get_users_courses":
                answer = [
                    {"id": 3, "fullname": "Mécanique du solide", "shortname": "MECA"},
                    {"id": 4, "fullname": "<span>Aéro</span> &amp; fluides"},
                ]
            elif function == "core_course_get_contents":
                answer = fake.contents()
            else:
                answer = {"exception": "x", "errorcode": "invalidrecord"}
            self._send(json.dumps(answer).encode("utf-8"))

        def do_GET(self) -> None:
            parts = urllib.parse.urlsplit(self.path)
            query = dict(urllib.parse.parse_qsl(parts.query))
            name = urllib.parse.unquote(parts.path.rsplit("/", 1)[-1])
            if query.get("token") != TOKEN:
                self._send(b'{"error":"invalid token"}')
                return
            if parts.path.startswith("/redirect"):
                self.send_response(302)
                self.send_header("Location", "http://example.invalid/steal")
                self.end_headers()
                return
            fake.downloads.append(name)
            self._send(fake.files[name], "application/octet-stream")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.base = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
