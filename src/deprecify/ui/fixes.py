"""The Fix it page's side of the server: one fix at a time, made in the background."""

from __future__ import annotations

import threading

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from deprecify.fix import GitError, Job
from deprecify.fix.view import view
from deprecify.ui.state import State
from deprecify.verify import cache

MOST = 200  # problems fixed together
NONE = {"state": "none"}


class Fixes:
    def __init__(self, state: State, sandbox=cache.docker) -> None:
        self._state, self._sandbox = state, sandbox
        self.job: Job | None = None

    def start(self, body: dict) -> dict:
        ids, picked = body.get("problems"), body.get("picked", {})
        if not isinstance(ids, list) or not 0 < len(ids) <= MOST or not isinstance(picked, dict):
            raise ValueError(f"problems: a list of 1 to {MOST} ids; picked: an object")
        found = [self._state.problem(str(id)) for id in dict.fromkeys(ids)]
        if None in found:
            raise ValueError("there is no problem with that id in the last scan")
        self.discard({})
        skip = (*self._state.exclude, *self._state.choices().skip)
        picked = {str(old): str(new) for old, new in picked.items()}
        self.job = Job(self._state.root, found, picked, skip, self._sandbox)
        threading.Thread(target=self.job.run, daemon=True).start()
        return self.view()

    def view(self) -> dict:
        return view(self.job) if self.job else NONE

    def skip_tests(self, body: dict) -> dict:
        self._current().skip_tests()
        return self.view()

    def save(self, body: dict) -> dict:
        job = self._current()
        if job.state != "ready" or not job.made.report.changes:
            raise ValueError("there is no finished change to save")
        job.save()
        return self.view()

    def patch(self) -> dict:
        return {"patch": self._current().patch()}

    def discard(self, body: dict) -> dict:
        job, self.job = self.job, None
        if job is not None:
            job.discard()
        return NONE

    def _current(self) -> Job:
        if self.job is None or self.job.made is None:
            raise ValueError("there is no fix here")
        return self.job


def routes(fixes: Fixes, state: State) -> list[Route]:
    def answer(path: str, act, method: str = "POST") -> Route:
        async def run(request: Request) -> Response:
            if not state.live:
                return JSONResponse({"error": "this is a saved report"}, status_code=409)
            try:
                body = [await request.json()] if method == "POST" else []
                if body and not isinstance(body[0], dict):
                    raise ValueError("expected a JSON object")
                return JSONResponse(await run_in_threadpool(act, *body))
            except ValueError as exc:
                return JSONResponse({"error": str(exc)}, status_code=400)
            except (GitError, OSError) as exc:
                return JSONResponse({"error": f"Not saved. {exc}"}, status_code=409)

        return Route(path, run, methods=[method])

    return [
        answer("/api/fix", fixes.view, "GET"),
        answer("/api/fix/patch", fixes.patch, "GET"),
        answer("/api/fix", fixes.start),
        answer("/api/fix/skip-tests", fixes.skip_tests),
        answer("/api/fix/save", fixes.save),
        answer("/api/fix/discard", fixes.discard),
    ]
