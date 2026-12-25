"""The Fix it page's side of the server: who may ask, what it answers, and one fix at a time."""

import json
import time

import pytest
from starlette.testclient import TestClient

from deprecify.audit import audit, to_dict
from deprecify.ui import serve
from deprecify.ui.fixes import Fixes
from deprecify.ui.saved import opened
from deprecify.ui.server import create_app
from deprecify.ui.state import State
from tests.test_dashboard import BASE, TOKEN, _client, _scanned
from tests.test_fix import MODEL, WEAK, git, repo  # noqa: F401  (a fixture)

GETS, POSTS = ("fix", "fix/patch"), ("fix", "fix/skip-tests", "fix/save", "fix/discard")


@pytest.fixture
def page(repo):  # noqa: F811
    state = State(
        repo, [], run=lambda root, exclude, say: audit(root, exclude=exclude, remember=False)
    )
    state.rescan()
    _scanned(state)
    fixes = Fixes(state, sandbox=lambda: None)
    app = create_app(state, TOKEN, serve.allowed_hosts("127.0.0.1", 8787), fixes)
    client = TestClient(app, base_url=BASE, headers={"Authorization": f"Bearer {TOKEN}"})
    client.repo, client.fixes = repo, fixes
    yield client
    fixes.discard({})


def ready(client) -> dict:
    deadline = time.monotonic() + 30
    while (now := client.get("/api/fix").json())["state"] == "working":
        assert time.monotonic() < deadline, now
        time.sleep(0.02)
    return now


def test_from_the_click_to_the_branch(page):
    assert page.get("/api/fix").json() == {"state": "none"}
    assert page.post("/api/fix", json={"problems": [WEAK, MODEL]}).json()["state"] == "working"
    now = ready(page)
    assert (now["state"], now["title"]) == ("ready", "Fix 2 problems found by Deprecify")
    assert [(f["file"], f["added"], f["removed"]) for f in now["files"]] == [
        ("app.py", 1, 1), ("requirements.txt", 1, 1)]  # fmt: skip
    assert now["tests"]["state"] == "not tested" and now["git"] and not now["saved"]
    assert now["left"] == {} and "+web-kit==1.2.4" in page.get("/api/fix/patch").json()["patch"]
    said = page.post("/api/fix/save", json={}).json()
    branch = said["saved"]["branch"]
    assert git(page.repo, "diff", "--name-only", "main", branch).split() == [
        "app.py",
        "requirements.txt",
    ]
    assert page.post("/api/fix/save", json={}).json()["saved"]["branch"] == branch  # once only
    assert page.post("/api/fix/discard", json={}).json() == {"state": "none"}


@pytest.mark.parametrize("body", [
    {}, {"problems": []}, {"problems": "all"}, {"problems": ["no-such-problem"]},
    {"problems": [WEAK], "picked": ["x"]}, {"problems": [WEAK] * 201}, [WEAK],
])  # fmt: skip
def test_a_request_that_makes_no_sense(page, body):
    answer = page.post("/api/fix", json=body)
    assert answer.status_code == 400 and answer.json()["error"]
    assert page.fixes.job is None


def test_nothing_to_save_yet(page):
    assert page.post("/api/fix/save", json={}).status_code == 400
    assert page.get("/api/fix/patch").status_code == 400


def test_a_new_fix_puts_the_old_one_away(page):
    page.post("/api/fix", json={"problems": [WEAK]})
    ready(page)
    old = page.fixes.job
    page.post("/api/fix", json={"problems": [MODEL]})
    assert ready(page)["problems"] == [MODEL]
    assert not old._work.exists() and page.fixes.job is not old


def test_git_saying_no_is_shown_and_can_be_tried_again(page):
    page.post("/api/fix", json={"problems": [WEAK]})
    ready(page)
    lock = page.repo / ".git" / "refs" / "heads" / "deprecify"
    lock.write_text("in the way", encoding="utf-8")
    answer = page.post("/api/fix/save", json={})
    assert answer.status_code == 409 and answer.json()["error"].startswith("Not saved. ")
    lock.unlink()
    assert page.post("/api/fix/save", json={}).json()["saved"]


@pytest.mark.parametrize("why", ["no token", "another address", "a saved report"])
def test_who_may_not_ask(page, why, tmp_path):
    if why == "a saved report":
        path = tmp_path / "report.json"
        path.write_text(json.dumps(to_dict(audit(page.repo, remember=False))), encoding="utf-8")
        page = _client(opened(path, []))
        code = 409
    elif why == "no token":
        page.headers.pop("Authorization")
        code = 401
    else:
        page.headers["Host"] = "evil.example"  # a name that somebody points at 127.0.0.1
        code = 400
    for path in POSTS:
        assert page.post(f"/api/{path}", json={"problems": [WEAK]}).status_code == code, path
    for path in GETS:
        assert page.get(f"/api/{path}").status_code == code, path


def test_stopping_the_tests_stops_the_container():
    from deprecify.fix import Job

    class Box:
        stopped = False

        def stop(self):
            self.stopped = True

    job = Job(None, [], {}, (), lambda: None)
    job._box = Box()
    job.skip_tests()
    assert job._box.stopped and job.stopped.is_set()
    job.discard()
