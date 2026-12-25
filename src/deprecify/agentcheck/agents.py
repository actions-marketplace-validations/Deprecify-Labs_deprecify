"""What an agent is to the check, the brief every agent gets, and an agent that replays
recorded attempts (for tests, demos and re-scoring, at no cost).

Another provider's agent only has to implement `solve`. Claude's is in claude.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from deprecify.agentcheck.docs import Docs
from deprecify.agentcheck.model import Attempt, Task
from deprecify.agentcheck.tasks import Suite

BRIEF = """You are a developer integrating {provider}'s API into a Python 3.12 program.

Task: {prompt}

Rules:
- Use only the documentation in the files you can list and read: the API's spec and docs.
- Write one complete program. Read the API's base URL from the environment variable
  API_BASE_URL and the API key from API_KEY; never hard-code either.
- {packages}
- Do the task once, print the result, and exit with status 0 when it worked.
- Submit the program with the submit tool when it's ready.
"""


def brief(task: Task, suite: Suite) -> str:
    packages = (f"You may use the standard library and these packages: {', '.join(suite.packages)}."
                if suite.packages else "Use only the standard library (urllib, json).")  # fmt: skip
    return BRIEF.format(provider=suite.provider, prompt=task.prompt, packages=packages)


class Agent(Protocol):
    """What `agent_check` asks for a program: Claude, or answers saved earlier."""

    name: str

    def solve(self, task: Task, suite: Suite, docs: Docs) -> Attempt: ...


class Recorded:
    """Replays attempts saved as JSON: {"agent": "...", "attempts": {"task-id": [{"code": ...}]}}.
    Repeated attempts at a task take the recorded ones in turn."""

    def __init__(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self.name = f"{data.get('agent', 'an agent')} (recorded)"
        self.attempts: dict[str, list[dict]] = data.get("attempts") or {}
        self.used: dict[str, int] = {}

    def solve(self, task: Task, suite: Suite, docs: Docs) -> Attempt:
        saved = self.attempts.get(task.id) or []
        if not saved:
            return Attempt(task.id, "", note="no recorded attempt for this task")
        index = self.used.get(task.id, 0)
        self.used[task.id] = index + 1
        raw = saved[index % len(saved)]
        return Attempt(task.id, str(raw.get("code") or ""), int(raw.get("turns") or 0),
                       float(raw.get("cost") or 0.0), str(raw.get("note") or ""))  # fmt: skip


def save(path: Path, agent: str, attempts: list[Attempt]) -> None:
    """Record attempts, to replay with `Recorded` later."""
    found: dict[str, list[dict]] = {}
    for attempt in attempts:
        found.setdefault(attempt.task, []).append(
            {
                "code": attempt.code,
                "turns": attempt.turns,
                "cost": attempt.cost,
                "note": attempt.note,
            }
        )
    path.write_text(
        json.dumps({"agent": agent, "attempts": found}, indent=2) + "\n", encoding="utf-8"
    )
