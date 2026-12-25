"""`deprecify audit` as JSON: the report that `deprecify ui report.json` opens."""

from __future__ import annotations

import json

from deprecify.audit import Audit, to_dict


def render(audit: Audit) -> str:
    return json.dumps(to_dict(audit), indent=2, ensure_ascii=False) + "\n"
