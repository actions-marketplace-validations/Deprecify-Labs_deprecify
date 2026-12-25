"""The health score, out of 100.

Every problem costs points: 8 when it's critical, 4 high, 2 medium, 1 low, and a quarter of
that when it can't stop the app by itself: it's only in tests, examples or docs, or in a
package that is only for development or that another package brings in. Then
`100 * e^(-points / 100)`: it falls fast at first and slower after, so a project with many
problems still sees each fix raise it.
Medium and low problems can only cost so much together, so many small things never hide
(or outweigh) one big one.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

from deprecify.audit.problem import CRITICAL, HIGH, LOW, MEDIUM, SEVERITIES, Problem

COST = {CRITICAL: 8.0, HIGH: 4.0, MEDIUM: 2.0, LOW: 1.0}
LIMIT = {MEDIUM: 40.0, LOW: 10.0}  # the most that all problems of this kind cost together
ELSEWHERE = 0.25  # every part but "code"


def cost(problem: Problem) -> float:
    return COST[problem.severity] * (1.0 if problem.part == "code" else ELSEWHERE)


def points(problems: Iterable[Problem]) -> float:
    spent = dict.fromkeys(SEVERITIES, 0.0)
    for problem in problems:
        spent[problem.severity] += cost(problem)
    return sum(min(total, LIMIT.get(name, math.inf)) for name, total in spent.items())


def from_points(total: float) -> int:
    """100 only when nothing is wrong, and never 0: rounding shouldn't hide the last problem."""
    return min(99, max(1, round(100 * math.exp(-total / 100)))) if total > 0 else 100


def score(problems: Iterable[Problem]) -> int:
    return from_points(points(problems))
