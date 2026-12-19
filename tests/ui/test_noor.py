"""Only localhost and temporary synthetic documents. No Noor installation required."""

import json
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from aerostudy.integrations.noor import HOST, Body, LocalAPI
from aerostudy.revision.sheets import Sheets
from aerostudy.security.data_control import files_to_export
from aerostudy.ui.pomodoro import Pomodoro
from tests.ui.conftest import Ui
from tests.ui.test_search import embedder_factory as embedder_factory
from tests.ui.test_search import indexed


def request(
    api: LocalAPI, path: str, data: Body | bytes, auth: str | None = None, origin: bool = False
) -> tuple[int, Body]:
    c = HTTPConnection(HOST, api.port, timeout=6)
    headers = {"Content-Type": "application/json"}
    if auth != "":
        headers["Authorization"] = "Bearer " + (api.token if auth is None else auth)
    if origin:
        headers["Origin"] = "https://example.invalid"
    try:
        c.request("POST", path, data if isinstance(data, bytes) else json.dumps(data), headers)
        r = c.getresponse()
        return r.status, json.loads(r.read())
    finally:
        c.close()


def test_listener(tmp_path: Path) -> None:
    def ok(path: str, data: Body) -> tuple[int, Body]:
        return 200, data

    api = LocalAPI(tmp_path, ok)
    try:
        assert api.server.server_address[0] == HOST and api.port > 0
        assert not api.server.verify_request(None, ("192.0.2.1", 2000))
        for _ in range(10):
            assert request(api, "/reviews", {}, "")[0] == 401
        assert request(api, "/reviews", {}, "wrong")[0] == 401
        assert request(api, "/reviews", {}, origin=True)[0] == 403
        for data in (b"[]", b"{", b'{"id":1,"id":2}', b"x" * 4097):
            assert request(api, "/reviews", data)[0] == 400
        with pytest.raises(OSError):
            LocalAPI(tmp_path, ok, port=api.port)
        with pytest.raises(FileExistsError):
            LocalAPI(tmp_path, ok)
        assert request(api, "/reviews", {}) == (200, {})
    finally:
        api.close()
    assert not api.path.exists()
    api.thread.join(3)
    assert not api.thread.is_alive()


def test_noor(ui: Ui, qtbot: QtBot) -> None:
    ui.window.show()
    indexed(ui, qtbot, "cm_mecanique_solide.pdf")
    panel = ui.window.open_settings("privacy").noor
    assert panel.api is None and not (ui.services.paths.data_dir / "noor_api.json").exists()
    panel.button.click()
    api = ui.window.noor.api
    assert api and api.path not in files_to_export(ui.services.paths)
    assert json.loads(api.path.read_text()) == {"token": api.token, "port": api.port}

    def call(path: str, data: Body, expected: int = 200) -> Body:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(request, api, path, data)
            qtbot.waitUntil(future.done, timeout=8000)
            code, result = future.result()
            assert code == expected
            return result

    try:
        call("/unknown", {}, 404)
        call("/sheets", {"document_id": True}, 400)
        call("/focus", {"subject": " "}, 400)
        call("/exercise", {"topic": "unknown"}, 400)
        call("/progress", {"extra": 1}, 400)
        call("/search", {"query": "a" * 201}, 400)
        assert call("/search", {"query": "force"})["hits"]
        assert call("/reviews", {}) == {"sessions": []}
        assert call("/progress", {})["completed"] == 0
        doc = ui.services.library.documents()[0]
        job = call("/sheets", {"document_id": doc.id}, 202)
        qtbot.waitUntil(lambda: all(h.wait(0) for h in panel.jobs.values()), timeout=10000)
        result = call("/jobs", job)
        assert result["state"] == "succeeded"
        sheets = Sheets(ui.services.database.db)
        key = sheets.listing()[0][0]
        assert key == result["sheet_id"]
        body = sheets.read(key)
        assert "Document fictif rédigé" not in body
        assert "page 2" in body
        call("/exercise", {"topic": "moment"})
        assert ui.window.current_screen == "exercises"
        call("/focus", {"subject": "Mécanique"})
        timer = QApplication.activeModalWidget()
        assert isinstance(timer, Pomodoro) and timer.deadline
        call("/focus", {"subject": "M"}, 409)
        timer.reject()
        assert any(n.title == ui.ctx.t("noor.saved") for n in ui.window.notifications.items)
    finally:
        panel.button.click()
    assert not api.path.exists() and api.closed.is_set()
    panel.button.click()
    other = ui.window.noor.api
    assert other and other.token != api.token
    ui.window.close()
    assert other.closed.is_set() and not other.path.exists()
