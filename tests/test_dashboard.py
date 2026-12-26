"""`deprecify ui`: the dashboard's data, its server's protections, and the command."""

import errno
import json
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import date
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from typer.testing import CliRunner

from deprecify.audit import audit, to_dict
from deprecify.cli import app as cli
from deprecify.ui import serve
from deprecify.ui.assets import ASSETS, TYPES
from deprecify.ui.saved import opened
from deprecify.ui.server import create_app
from deprecify.ui.state import State

runner = CliRunner()
TOKEN = "test-token-0123456789"
BASE = "http://127.0.0.1:8787"
APP = """import openai
from openai import OpenAI

openai.ChatCompletion.create(model="gpt-4-32k", messages=[])
client = OpenAI()
client.models.list()
"""


def _repo(tmp_path: Path) -> Path:
    files = {
        "app.py": APP,
        "requirements.txt": "openai==0.28.1\nstripe>=7\n",
        "billing.py": "import stripe\nstripe.Customer.create(email='a@example.com')\n",
        ".env": "OPENAI_MODEL=gpt-4-32k\nOPENAI_API_KEY=sk-not-a-real-key\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def _run(root, exclude, say=None):
    return audit(root, exclude=exclude, as_of=date(2026, 12, 13))


def _scanned(state: State) -> State:
    deadline = time.monotonic() + 30
    while state.scanning and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not state.scanning, "the scan didn't finish"
    return state


def _state(tmp_path: Path, exclude=()) -> State:
    state = State(_repo(tmp_path), list(exclude), run=_run)
    assert state.rescan()
    return _scanned(state)


def _client(state: State) -> TestClient:
    app = create_app(state, TOKEN, serve.allowed_hosts("127.0.0.1", 8787))
    return TestClient(app, base_url=BASE, headers={"Authorization": f"Bearer {TOKEN}"})


def test_code_is_shown_only_for_files_the_scan_reported(tmp_path):
    state = _state(tmp_path)
    shown = state.snippet("app.py", 4)
    assert shown["start"] == 1 and shown["lines"][3].startswith("openai.ChatCompletion")
    assert len(shown["lines"]) == 6  # three lines either side, cut at both ends of the file
    env = state.snippet(".env", 1)  # a config file: only the line itself
    assert env["lines"] == ["OPENAI_MODEL=gpt-4-32k"]
    assert state.snippet(".env", 2) is None  # the key on the next line isn't a place
    assert state.snippet("app.py", 3) is None  # nor is a blank line in a reported file
    (tmp_path / "notes.txt").write_text("secret\n", encoding="utf-8")
    for file, line in [("notes.txt", 1), ("../app.py", 1), ("app.py", 0), ("app.py", 99)]:
        assert state.snippet(file, line) is None


def test_code_is_never_read_through_a_link_that_leaves_the_folder(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("import openai\nopenai.Model.list()\n", encoding="utf-8")
    root = tmp_path / "repo"
    root.mkdir()
    (root / "app.py").symlink_to(outside)
    state = State(root, [], run=_run)
    state.rescan()
    _scanned(state)
    assert state.data["services"], "the scan follows the link"
    assert state.snippet("app.py", 1) is None


def test_the_api_needs_the_token_and_the_page_does_not(tmp_path):
    client = _client(_state(tmp_path))
    page = client.get("/", headers={"Authorization": ""})
    assert page.status_code == 200 and "app.js" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
    for auth in ("", "Bearer wrong", f"Basic {TOKEN}", TOKEN + "x"):
        assert client.get("/api/report", headers={"Authorization": auth}).status_code == 401
    assert client.get("/api/report").status_code == 200


def test_other_host_names_are_refused(tmp_path):
    client = _client(_state(tmp_path))
    assert client.get("/api/status", headers={"Host": "evil.example:8787"}).status_code == 400
    assert client.get("/", headers={"Host": "127.0.0.1"}).status_code == 400  # wrong port
    assert client.get("/api/status", headers={"Host": "localhost:8787"}).status_code == 200


def test_only_the_bundled_files_are_served(tmp_path):
    client = _client(_state(tmp_path))
    assert {"index.html", "app.js", "pages/overview.js", "theme.css"} <= set(ASSETS)
    for name, body in ASSETS.items():
        response = client.get(f"/assets/{name}")
        assert response.status_code == 200 and response.content == body
        assert response.headers["content-type"] == TYPES[Path(name).suffix]
    for name in ("server.py", "..%2Fserver.py", "missing.js", "pages"):
        assert client.get(f"/assets/{name}").status_code == 404


def test_report_and_code(tmp_path):
    client = _client(_state(tmp_path))
    report = client.get("/api/report").json()
    assert report["status"]["state"] == "ready" and report["status"]["live"] is True
    assert report["services"][0]["service"] == "OpenAI" and report["days"][0]["score"]
    assert client.get("/api/code", params={"file": "app.py", "line": "4"}).status_code == 200
    for params in ({"file": "app.py", "line": "x"}, {"file": "notes.txt", "line": "1"}, {}):
        assert client.get("/api/code", params=params).status_code == 404


def test_ignore_a_problem_and_show_it_again(tmp_path):
    client = _client(_state(tmp_path))
    before = client.get("/api/report").json()
    first = before["problems"][0]["id"]
    body = {"problem": first, "reason": "Only in\nan old demo", "days": 30}
    assert client.post("/api/ignore", json=body).status_code == 200
    after = client.get("/api/report").json()
    assert first not in {p["id"] for p in after["problems"]}
    assert after["ignored"][0]["reason"] == "Only in an old demo" and after["ignored"][0]["until"]
    assert after["score"]["now"] > before["score"]["now"], "without another scan"
    assert "[[ignore]]" in (tmp_path / "deprecify.toml").read_text(encoding="utf-8")
    body.pop("days")  # until it changes
    assert client.post("/api/ignore", json=body).status_code == 200
    assert client.get("/api/report").json()["ignored"][0]["until"] == ""
    assert client.post("/api/unignore", json={"problem": first}).status_code == 200
    assert client.get("/api/report").json()["problems"] == before["problems"]


def test_folders_to_skip_and_bad_requests(tmp_path):
    state = _state(tmp_path)
    client = _client(state)
    assert client.post("/api/skip", json={"skip": ["billing.py", "old/"]}).status_code == 200
    assert client.post("/api/rescan", json={}).status_code == 202
    _scanned(state)
    report = client.get("/api/report").json()
    assert report["skip"] == ["billing.py", "old"] and report["read"]["files"] == 1
    assert client.get("/api/code", params={"file": "billing.py", "line": "2"}).status_code == 404
    for path, body in [
        ("ignore", {"problem": "nothing"}),
        ("ignore", {"problem": report["problems"][0]["id"], "days": 7}),
        ("skip", {"skip": "tests"}),
        ("skip", {"skip": ["x" * 201]}),
        ("skip", []),
        ("settings", {"colours": "pink"}),
        ("settings", {"token": "x"}),
    ]:
        assert client.post(f"/api/{path}", json=body).status_code == 400, body
    assert client.post("/api/skip", content=b"{").status_code == 400
    (tmp_path / "deprecify.toml").write_text("skip = 3", encoding="utf-8")
    refused = client.post("/api/skip", json={"skip": []})
    assert refused.status_code == 400 and "Correct the file first" in refused.json()["error"]
    assert (tmp_path / "deprecify.toml").read_text(encoding="utf-8") == "skip = 3"


def test_settings_belong_to_the_computer_not_the_project(tmp_path, data_folder):
    client = _client(_state(tmp_path))
    assert client.get("/api/settings").json()["colours"] == "light"
    assert client.post("/api/settings", json={"colours": "dark"}).status_code == 200
    assert client.get("/api/settings").json()["colours"] == "dark"
    assert (data_folder / "settings.json").exists() and not (tmp_path / "deprecify.toml").exists()


def test_the_report_can_be_saved_as_one_file(tmp_path):
    client = _client(_state(tmp_path))
    plain, full = (client.get("/api/page", params=p) for p in ({}, {"code": "1"}))
    assert plain.headers["content-type"] == "application/octet-stream"
    assert plain.text.startswith("<!DOCTYPE html>") and str(tmp_path) not in plain.text
    assert len(full.text) > len(plain.text) and "import openai" in full.text


def test_a_saved_report_opens_and_nothing_in_it_changes(tmp_path):
    (tmp_path / "repo").mkdir()
    data = to_dict(_run(_repo(tmp_path / "repo"), []))
    path = tmp_path / "report.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    state = opened(path, [])
    client = _client(state)
    assert state.rescan() is False
    shown = client.get("/api/report").json()
    assert shown["problems"] == data["problems"] and shown["status"]["live"] is False
    assert client.get("/api/code", params={"file": "app.py", "line": "4"}).status_code == 404
    first = {"problem": data["problems"][0]["id"]}
    assert client.post("/api/ignore", json=first).status_code == 409
    assert client.post("/api/settings", json={"colours": "auto"}).status_code == 200
    for text, error in [("{", "can't read"), ("[]", "isn't a report"),
                        (json.dumps({**data, "format": 99}), "newer Deprecify")]:  # fmt: skip
        path.write_text(text, encoding="utf-8")
        result = runner.invoke(cli, ["ui", str(path), "--no-browser"])
        assert result.exit_code == 2 and error in result.output.replace("\n", " ")


def test_the_page_waits_while_the_first_scan_runs(tmp_path):
    release = threading.Event()

    def slow(root, exclude, say):
        release.wait(10)
        return _run(root, exclude)

    state = State(_repo(tmp_path), [], run=slow)
    state.rescan()
    client = _client(state)
    assert client.get("/api/report").status_code == 202
    assert client.post("/api/rescan", json={}).status_code == 409  # one scan at a time
    release.set()
    _scanned(state)
    assert client.get("/api/report").status_code == 200


def test_a_failed_scan_is_reported(tmp_path):
    def broken(root, exclude, say):
        raise RuntimeError("disk on fire")

    state = State(tmp_path, [], run=broken)
    state.rescan()
    _scanned(state)
    response = _client(state).get("/api/report")
    assert response.status_code == 503 and "disk on fire" in response.json()["error"]


def test_bind_moves_on_when_the_port_is_taken():
    taken = serve.bind("127.0.0.1", 0)
    port = taken.getsockname()[1]
    try:
        sock = serve.bind("127.0.0.1", port)
        assert sock.getsockname()[1] != port
        sock.close()
    finally:
        taken.close()
    assert serve.allowed_hosts("0.0.0.0", 80) is None
    assert "[::1]:8787" in serve.allowed_hosts("127.0.0.1", 8787)


def test_bind_gives_up_after_twenty_ports(monkeypatch):
    def busy(self, address):
        raise OSError(errno.EADDRINUSE, "in use")

    monkeypatch.setattr(socket.socket, "bind", busy)
    with pytest.raises(OSError, match="all in use"):
        serve.bind("127.0.0.1", 9000)


def test_run_prints_the_link_and_opens_the_browser(tmp_path, monkeypatch):
    opened, said = [], []

    def fake_run(self, sockets=None):
        self.started = True
        time.sleep(0.2)  # long enough for the browser thread to see it
        sockets[0].close()

    monkeypatch.setattr(serve.uvicorn.Server, "run", fake_run)
    monkeypatch.setattr(serve.webbrowser, "open", opened.append)
    serve.run(tmp_path, host="127.0.0.1", port=0, exclude=[], password=None,
              open_browser=True, say=said.append)  # fmt: skip
    assert re.fullmatch(r"Deprecify dashboard: http://127\.0\.0\.1:\d+/#token=[\w-]{32}", said[0])
    assert opened == [said[0].split(": ", 1)[1]]
    serve.run(tmp_path, host="::1", port=0, exclude=[], password="a-long-password",
              open_browser=False, say=said.append)  # fmt: skip
    assert "token" not in said[2] and "[::1]" in said[2]
    serve.run(tmp_path, host="0.0.0.0", port=0, exclude=[], password="a-long-password",
              open_browser=True, say=said.append)  # fmt: skip
    assert "every network address" in said[4] and "0.0.0.0" not in said[4]
    assert len(opened) == 1  # no browser for a server shared with the network
    assert not any("a-long-password" in line for line in said)


def test_the_command_checks_its_options(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(serve, "run", lambda root, **kw: calls.append((root, kw)))
    result = runner.invoke(cli, ["ui", str(tmp_path), "--no-browser", "-x", "tests"])
    assert result.exit_code == 0, result.output
    assert calls[0][1]["exclude"] == ["tests"] and calls[0][1]["open_browser"] is False
    for args, error in [
        (["--host", "0.0.0.0"], "set a --password"),
        (["--password", "short"], "at least 12"),
        (["--port", "70000"], "between 0 and 65535"),
    ]:
        result = runner.invoke(cli, ["ui", str(tmp_path), *args])
        assert result.exit_code == 2 and error in result.output
    env = {"DEPRECIFY_UI_PASSWORD": "a-long-password"}
    assert runner.invoke(cli, ["ui", str(tmp_path), "--host", "0.0.0.0"], env=env).exit_code == 0
    assert runner.invoke(cli, ["ui", str(tmp_path / "missing")]).exit_code == 2


def test_the_command_says_when_the_dashboard_is_damaged(tmp_path, monkeypatch):
    for module in ("deprecify.ui.serve", "starlette"):
        monkeypatch.setitem(__import__("sys").modules, module, None)
    result = runner.invoke(cli, ["ui", str(tmp_path)])
    assert result.exit_code == 2 and "Install Deprecify again" in result.output


def test_a_port_in_use_is_reported(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("ports 8787 to 8806 are all in use")

    monkeypatch.setattr(serve, "run", refuse)
    result = runner.invoke(cli, ["ui", str(tmp_path)])
    assert result.exit_code == 2 and "all in use" in result.output


def test_the_real_dashboard_opens_within_ten_seconds(tmp_path):
    """The command as a user runs it: a real server on a free port, then the page and data."""
    started = time.monotonic()
    command = [sys.executable, "-c", "from deprecify.cli import app; app()", "ui",
               str(_repo(tmp_path)), "--no-browser", "--port", "0"]  # fmt: skip
    process = subprocess.Popen(
        command, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace"
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # no proxies
    try:
        url = process.stderr.readline().split(": ", 1)[1].strip()
        base, token = url.split("#token=")
        request = urllib.request.Request(base + "api/report")
        request.add_header("Authorization", f"Bearer {token}")
        while time.monotonic() - started < 10:
            try:
                with opener.open(request, timeout=1) as response:
                    if response.status == 200:
                        report = json.load(response)
                        break
            except OSError:
                pass  # not listening yet
            time.sleep(0.05)
        else:
            pytest.fail("the dashboard didn't serve its data within 10 seconds")
        assert report["services"][0]["service"] == "OpenAI"
        with opener.open(base, timeout=1) as response:
            assert b"assets/app.js" in response.read()
    finally:
        process.terminate()
        process.wait(10)
