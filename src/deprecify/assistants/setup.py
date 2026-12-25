"""One-line setup for each assistant, and the rule that tells it to check with Deprecify.

All four start the same server the same way: `uvx` runs `deprecify mcp` with the `mcp` extra,
so nothing is installed into the project. It comes from PyPI.
"""

from __future__ import annotations

import base64
import json
import shlex
from urllib.parse import quote

SOURCE = "deprecify[mcp]"
SERVER = {"command": "uvx", "args": ["--from", SOURCE, "deprecify", "mcp"]}
CLIENTS = ("claude", "codex", "cursor", "antigravity")
NAMES = {
    "claude": "Claude Code",
    "codex": "Codex",
    "cursor": "Cursor",
    "antigravity": "Antigravity",
}
RULE = """## Deprecated APIs and retired models

Before adding or changing an AI model ID, an SDK call or an API endpoint, check it with
Deprecify's `is_retired` tool. If it is retired or deprecated, use the replacement it names
and link the provider's notice. To see what this repository already uses that is affected,
call `check_code`; to fix it, show the user `plan_migration` before `apply_migration`.

## Packages

Before adding or upgrading a package, ask Deprecify's `check_package`. Don't add one that is
harmful or that doesn't exist, and use the version it names when this one has a known
security problem. For everything that is wrong in this repository, call `audit_repository`.
"""
# Where each assistant reads a project's MCP servers and its standing instructions.
FILES = {
    "claude": (".mcp.json", "CLAUDE.md"),
    "codex": (".codex/config.toml", "AGENTS.md"),
    "cursor": (".cursor/mcp.json", ".cursor/rules/deprecify.mdc"),
    "antigravity": (".agents/mcp_config.json", ".agents/rules/deprecify.md"),
}


def command() -> str:
    return shlex.join([SERVER["command"], *SERVER["args"]])


def cursor_link() -> str:
    config = base64.b64encode(json.dumps(SERVER, separators=(",", ":")).encode()).decode()
    return f"cursor://anysphere.cursor-deeplink/mcp/install?name=deprecify&config={quote(config)}"


def codex_table() -> str:
    args = ", ".join(json.dumps(arg) for arg in SERVER["args"])
    return f'[mcp_servers.deprecify]\ncommand = "{SERVER["command"]}"\nargs = [{args}]\n'


def json_config() -> str:
    return json.dumps({"mcpServers": {"deprecify": SERVER}}, indent=2) + "\n"


def instructions(client: str) -> str:
    """How to add Deprecify to one assistant: the quick way, and the file it reads."""
    config, rules = FILES[client]
    quick = {
        "claude": f"claude mcp add --scope project deprecify -- {command()}",
        "codex": f"codex mcp add deprecify -- {command()}",
        "cursor": f"Open this link: {cursor_link()}",
        "antigravity": f"Settings > Installed MCP Servers, or add to {config}:",
    }[client]
    body = codex_table() if client == "codex" else json_config()
    lines = "".join(f"    {line}\n" for line in body.splitlines())
    tail = f"deprecify assistants {client} --write adds both"
    head = f"{NAMES[client]}\n  {quick}\n\n  Or put this in {config}:\n"
    return f"{head}{lines}\n  And the rule in {rules} ({tail}).\n"
