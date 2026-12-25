"""What a project decided about licences: [licences] in its deprecify.toml."""

from __future__ import annotations

from dataclasses import dataclass, field

TEAM, WEBSITE, INSTALL = AUDIENCES = ("team", "website", "install")
RULES = ("allow", "review", "block")


@dataclass
class Rules:
    audience: str = WEBSITE
    chosen: bool = False  # somebody said who uses the app; if not, "website" is a guess
    own: dict[str, str] = field(default_factory=dict)  # licence -> one of RULES


def read_rules(raw: object) -> Rules:
    if not isinstance(raw, dict):
        raise ValueError("[licences] must be a table")
    audience, own = raw.get("audience"), {}
    if audience is not None and audience not in AUDIENCES:
        raise ValueError(f"audience must be one of {', '.join(AUDIENCES)}")
    for rule in RULES:
        names = raw.get(rule, [])
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError(f'{rule} must be a list such as ["MPL-2.0"]')
        own |= dict.fromkeys(names, rule)
    return Rules(audience or Rules.audience, audience is not None, own)
