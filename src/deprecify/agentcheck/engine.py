"""`agent_check()`: give an agent only an API's docs and spec, ask it for each task's
integration a few times, run every program against a mock of the API, and score them."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

from deprecify.agentcheck import run, score
from deprecify.agentcheck.agents import Agent
from deprecify.agentcheck.docs import Docs
from deprecify.agentcheck.model import Report
from deprecify.agentcheck.tasks import METHODS, Suite


def operations(document: dict) -> set[str]:
    return {
        f"{method.upper()} {path}"
        for path, item in (document.get("paths") or {}).items() if isinstance(item, dict)
        for method in METHODS if isinstance(item.get(method), dict)
    }  # fmt: skip


def agent_check(
    document: dict,
    suite: Suite,
    docs: Docs,
    agent: Agent,
    sandbox,
    *,
    attempts: int = 3,
    timeout: int = 900,
    say: Callable[[str], None] = lambda text: None,
) -> Report:
    report = Report(suite.provider, agent.name, sandbox.name)
    known = operations(document)
    for task in suite.tasks:
        if unknown := [op for op in task.expect if op not in known]:
            report.skipped.append(f"{task.id}: the spec has no {', '.join(unknown)}")
    tasks = [t for t in suite.tasks if all(op in known for op in t.expect)]
    tries = []
    for task in tasks:
        for number in range(1, attempts + 1):
            say(f"{task.id}: attempt {number} of {attempts}")
            tries.append((task, agent.solve(task, suite, docs)))
    programs = [attempt for _, attempt in tries if attempt.code]
    ran: dict[int, run.Ran] = {}
    if programs:
        with tempfile.TemporaryDirectory(prefix="deprecify-agent-") as temp:
            say("Installing the packages the programs may use")
            problem = run.prepare(Path(temp), document, suite.packages, sandbox, timeout)
            if problem:
                report.skipped.append(f"no program could run: {problem}")
            else:
                say(f"Running {len(programs)} programs against a mock of the API")
                results = run.run_all(
                    Path(temp), programs, suite.provider, document, sandbox, timeout
                )
                ran = {id(a): r for a, r in zip(programs, results, strict=True)}
    report.outcomes = [score.judge(task, attempt, ran.get(id(attempt))) for task, attempt in tries]
    return report
