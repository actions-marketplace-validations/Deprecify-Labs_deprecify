"""How serious a problem is, from its CVSS 3 vector: https://www.first.org/cvss/v3.1/specification-document

Only used when nobody has given it a level in words. CVSS 4 needs a table of 270 scores, so a
problem that has only that stays "not rated yet"."""

from __future__ import annotations

import math

_AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}
_AC = {"L": 0.77, "H": 0.44}
_PR = {"N": (0.85, 0.85), "L": (0.62, 0.68), "H": (0.27, 0.5)}  # (scope unchanged, changed)
_UI = {"N": 0.85, "R": 0.62}
_CIA = {"H": 0.56, "L": 0.22, "N": 0.0}
LEVELS = ((9.0, "critical"), (7.0, "high"), (4.0, "medium"), (0.1, "low"))


def _round_up(value: float) -> float:
    whole = round(value * 100_000)
    return whole / 100_000 if whole % 10_000 == 0 else (math.floor(whole / 10_000) + 1) / 10


def base_score(vector: str) -> float | None:
    """None when it isn't a full CVSS 3.0 or 3.1 vector."""
    if not vector.startswith("CVSS:3"):
        return None
    m = dict(part.split(":", 1) for part in vector.split("/") if ":" in part)
    try:
        changed = m["S"] == "C"
        impact = 1 - (1 - _CIA[m["C"]]) * (1 - _CIA[m["I"]]) * (1 - _CIA[m["A"]])
        ease = 8.22 * _AV[m["AV"]] * _AC[m["AC"]] * _PR[m["PR"]][changed] * _UI[m["UI"]]
    except KeyError:
        return None
    harm = 7.52 * (impact - 0.029) - 3.25 * (impact - 0.02) ** 15 if changed else 6.42 * impact
    if harm <= 0:
        return 0.0
    return _round_up(min((1.08 if changed else 1) * (harm + ease), 10))


def level(vector: str) -> str:
    score = base_score(vector)
    return next((name for least, name in LEVELS if score is not None and score >= least), "")
