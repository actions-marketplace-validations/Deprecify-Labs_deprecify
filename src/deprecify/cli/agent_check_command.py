"""`deprecify agent-check SPEC`: can AI coding agents integrate this API from its docs alone?"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Annotated

import typer

from deprecify.cli.agent_options import (
    AgentName,
    AgentOption,
    AttemptsOption,
    DocsOption,
    LimitOption,
    MaxCost,
    MonthlyCap,
    RecordedOption,
    RecordOption,
    TasksOption,
    TimeoutOption,
)  # fmt: skip
from deprecify.cli.common import Format, Output, emit, fail, fmt, say
from deprecify.extras import missing
from deprecify.verify.cache import folder


def agent_check(
    spec: Annotated[str, typer.Argument(help="The API's OpenAPI spec: a file or an https URL.")],
    docs: Annotated[Path | None, DocsOption] = None,
    tasks: Annotated[Path | None, TasksOption] = None,
    limit: Annotated[int, LimitOption] = 5,
    agent: Annotated[AgentName, AgentOption] = AgentName.recorded,
    recorded: Annotated[Path | None, RecordedOption] = None,
    record: Annotated[Path | None, RecordOption] = None,
    attempts: Annotated[int, AttemptsOption] = 3,
    max_cost: Annotated[float, MaxCost] = 2.0,
    monthly_cap: Annotated[float | None, MonthlyCap] = None,
    timeout: Annotated[int, TimeoutOption] = 900,
    output_format: Annotated[Format, fmt("text, json or html")] = Format.text,
    output: Output = None,
) -> None:
    """Give an AI agent only an API's docs and spec, ask it to build standard integrations,
    run them against a mock of the API in Docker, and score them."""
    from deprecify.agentcheck import agents
    from deprecify.agentcheck import tasks as task_files
    from deprecify.agentcheck.docs import Docs
    from deprecify.agentcheck.engine import agent_check as run
    from deprecify.openapi import SpecError, load_spec
    from deprecify.output import agent_html, agent_text
    from deprecify.verify import Docker

    if output_format not in (Format.text, Format.json, Format.html):
        fail("agent-check supports --format text, json or html")
    try:
        document = load_spec(spec)
        suite = task_files.load(tasks) if tasks else task_files.derive(document, limit)
    except (SpecError, ValueError, OSError) as exc:
        fail(str(exc))
    if not Docker.available():  # the programs are AI-written: they only run in a container
        fail("agent-check runs the agents' programs in Docker, which isn't running here")
    chosen = _agent(agent, recorded, max_cost, monthly_cap)
    source = Path(spec)
    if spec.startswith("https://"):  # saved as a file the agent can read
        source = Path(tempfile.mkdtemp(prefix="deprecify-spec-")) / "openapi.json"
        source.write_text(json.dumps(document, indent=1), encoding="utf-8")
    report = run(document, suite, Docs.gather(source, docs), chosen, Docker(folder()),
                 attempts=attempts, timeout=timeout, say=say)  # fmt: skip
    if record:
        agents.save(record, chosen.name, [o.attempt for o in report.outcomes])
    if output_format == Format.json:
        emit(json.dumps(agent_text.to_dict(report), indent=2), output)
    else:
        emit((agent_html if output_format == Format.html else agent_text).render(report), output)


def _agent(name: AgentName, recorded: Path | None, max_cost: float, monthly_cap: float | None):
    from deprecify.agentcheck.agents import Recorded

    if name == AgentName.recorded:
        if recorded is None:
            fail("--agent recorded needs --recorded FILE (saved with --record)")
        return Recorded(recorded)
    try:
        from deprecify.agentcheck.claude import Claude
        from deprecify.ai import keys
        from deprecify.ai.budget import MONTHLY_CAP, Budget
    except ImportError as exc:
        fail(missing("--agent claude", "ai", exc))
    default = float(os.environ.get("DEPRECIFY_MONTHLY_CAP", MONTHLY_CAP))
    cap = monthly_cap if monthly_cap is not None else default
    say(f"Claude uses {keys.source()}, at most ${max_cost:.2f} this run")
    return Claude(Budget(max_cost, cap), key=keys.stored())
