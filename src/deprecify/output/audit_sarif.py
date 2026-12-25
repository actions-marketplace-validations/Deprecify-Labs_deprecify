"""`deprecify audit` as SARIF 2.1.0, for GitHub code scanning and other tools."""

from __future__ import annotations

import json

from deprecify import __version__
from deprecify.audit import Audit, Problem
from deprecify.audit.problem import CODE, SECURITY
from deprecify.output.audit_summary import KIND
from deprecify.output.audit_text import breaks
from deprecify.output.sarif import SCHEMA

LEVEL = {"critical": "error", "high": "error", "medium": "warning", "low": "note"}
# GitHub sorts security results by this number, from 0 to 10.
SERIOUS = {"critical": "9.5", "high": "8.0", "medium": "5.5", "low": "2.0"}


def _message(problem: Problem) -> str:
    return " ".join(filter(None, [f"{problem.title}.", problem.why, breaks(problem), problem.fix]))


def _rule(problem: Problem) -> dict:
    text = _message(problem)
    rule = {
        "id": problem.id,
        "shortDescription": {"text": problem.title},
        "fullDescription": {"text": text},
        "help": {"text": f"{text} Source: {problem.source}" if problem.source else text},
        "properties": {"tags": [KIND[problem.kind], problem.subject]},
    }
    if problem.source:
        rule["helpUri"] = problem.source
    if problem.kind in (SECURITY, CODE):
        rule["properties"]["security-severity"] = SERIOUS[problem.severity]
        rule["properties"]["tags"].append("security")
    return rule


def to_dict(audit: Audit) -> dict:
    results = [
        {
            "ruleId": problem.id,
            "level": LEVEL[problem.severity],
            "message": {"text": _message(problem)},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": place.file, "uriBaseId": "%SRCROOT%"},
                        "region": {"startLine": max(1, place.line)},
                    }
                }
            ],
        }
        for problem in audit.problems
        for place in problem.places
    ]
    driver = {
        "name": "Deprecify audit",
        "version": __version__,
        "informationUri": "https://github.com/Deprecify-Labs/deprecify",
        "rules": [_rule(problem) for problem in audit.problems],
    }
    return {
        "$schema": SCHEMA,
        "version": "2.1.0",
        "runs": [{"tool": {"driver": driver}, "results": results}],
    }


def render(audit: Audit) -> str:
    return json.dumps(to_dict(audit), indent=2) + "\n"
