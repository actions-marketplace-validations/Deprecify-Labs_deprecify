"""Licences: their proper names, what each asks of you, and a notices file.

* `names`:      "The MIT License (MIT)" and 170 other ways to write a licence, as SPDX names
* `expression`: "MIT OR Apache-2.0"
* `kinds`:      what each kind lets you do, and the result for your app
* `rules`:      who uses the app, and what the project decided itself
* `notices`:    the file to ship with an app that people install

A guide, not legal advice. A licence that nobody could read is "Unknown", never a guess.
"""

from deprecify.licences.kinds import RESULTS, judge, kind
from deprecify.licences.names import UNKNOWN, proper
from deprecify.licences.python import from_python
from deprecify.licences.rules import AUDIENCES, RULES, Rules

__all__ = [
    "AUDIENCES", "RESULTS", "RULES", "UNKNOWN", "Rules", "from_python", "judge", "kind", "proper",
]  # fmt: skip
