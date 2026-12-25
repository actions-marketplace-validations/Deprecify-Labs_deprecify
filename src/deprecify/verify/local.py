"""Run a project's install and tests on this machine, without a container, when asked."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from deprecify.verify.sandbox import TEXT, Result, caches

SAFE_ENV = ("PATH", "LANG", "LC_ALL", "TMPDIR", "SYSTEMROOT")  # passed on by the local sandbox
NO_SH = (
    "the local sandbox runs the tests with `sh`, which this machine doesn't have: on Windows,"
    " run Deprecify in WSL or Git Bash, or use --sandbox docker"
)


class Local:
    name = "this machine, without a container: the tests can reach the network"

    def __init__(self, cache: Path) -> None:
        self.cache = cache

    def run(self, work: Path, script: str, *, network: bool, timeout: int, image: str) -> Result:
        env = {key: os.environ[key] for key in SAFE_ENV if key in os.environ}
        env |= {"HOME": str(work / ".deprecify"), **dict(caches(str(self.cache)))}
        try:
            done = subprocess.run(["sh", "-c", script], cwd=work, env=env, capture_output=True,
                                  timeout=timeout, **TEXT)  # fmt: skip
        except subprocess.TimeoutExpired:
            return Result(124, f"timed out after {timeout} s")
        except FileNotFoundError:  # Windows has no sh outside Git Bash and WSL
            return Result(127, NO_SH)
        return Result(done.returncode, done.stdout + done.stderr)
