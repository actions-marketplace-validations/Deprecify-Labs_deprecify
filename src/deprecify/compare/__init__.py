"""Will an upgrade break the code? Compare the old package with the new one, and look for the
names that this code uses. Both are read, never run.

* `uses`:    the names of a package that the code uses, and where
* `python`:  what a wheel offers
* `scripts`: what an npm package offers
* `java`:    what a jar offers
* `answer`:  the names that were there and are gone

"All there" isn't "safe": a function can stay and do something else.
"""

from deprecify.compare.answer import Compared, compare

__all__ = ["Compared", "compare"]
