"""What the page asks for beside the report: a comparison of two versions of a package, the
notices file, and the whole report as one file to share."""

from __future__ import annotations

from dataclasses import asdict

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from deprecify import settings
from deprecify.advisories.data import normal
from deprecify.audit.notices import notices_file
from deprecify.compare import compare
from deprecify.output import audit_html
from deprecify.ui.state import State

OFF = "Newest versions and licences are turned off in Settings, so nothing can be asked."


def _compare(state: State, id: str) -> dict:
    """Both versions of the package are read from its registry, in memory, and never run."""
    problem = state.problem(id)
    if problem is None or not problem.upgrade:
        raise ValueError("there is no upgrade with that id in the last scan")
    if not settings.load().lookups:
        raise ValueError(OFF)
    ecosystem, name = problem.package["ecosystem"], problem.package["name"]
    have, to = next(iter(problem.upgrade.items()))
    stock = state.audit.stock
    if not all(p.public for p in stock.inventory.by_name()[ecosystem, normal(ecosystem, name)]):
        raise ValueError(f"{name} comes from a private registry, so it isn't asked for.")
    found = compare(stock.root, stock.usage, ecosystem, name, have, to)
    return {**asdict(found), "lines": found.lines}


def routes(state: State) -> list[Route]:
    async def ask(request: Request) -> Response:
        try:
            body = await request.json()
            found = await run_in_threadpool(_compare, state, str(body.get("problem", "")))
        except (ValueError, AttributeError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return JSONResponse(found)

    def file(request: Request) -> Response:
        if state.audit is None:
            return JSONResponse({"error": "there is no scan yet"}, status_code=409)
        return PlainTextResponse(notices_file(state.audit))

    async def page(request: Request) -> Response:
        if state.audit is None:
            return JSONResponse({"error": "there is no scan yet"}, status_code=409)
        code = request.query_params.get("code") == "1"
        made = await run_in_threadpool(audit_html.render, state.audit, code)
        return Response(made, media_type="application/octet-stream")  # to save, not to open here

    return [
        Route("/api/page", page),
        Route("/api/compare", ask, methods=["POST"]),
        Route("/api/notices", file),
    ]
