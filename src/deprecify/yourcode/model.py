"""One place in the project's own code that a check found."""

from __future__ import annotations

import re
from dataclasses import dataclass

# An `if` around it that says so: only on a developer's own computer, or only when somebody asks.
WANTED = re.compile(r"verif|insecure|self.?signed|skip|trust|allow|debug|local|\bdev|develop"
                    r"|NODE_ENV|test|unsafe|ignore|check|valid|disable|secure|mode",
                    re.I)  # fmt: skip
# Words of such an option anywhere in the same function.
OPTION = re.compile(r"bypass|insecure|self_?signed|(verify|ignore|skip|validate|check|disable)_?"
                    r"(ssl|tls|cert)|ssl_?(verify|check)|accept_?invalid", re.I)  # fmt: skip
HERE = re.compile(r"\b(localhost|127\.0|0\.0\.0\.0|host\.docker)|\[::1\]")


@dataclass(frozen=True)
class Hit:
    rule: str  # a section of rules.toml, or "secret-" and a section of keys.toml
    file: str  # relative to the scanned folder
    line: int
    what: str  # what is there, in a few words; never a key in full
