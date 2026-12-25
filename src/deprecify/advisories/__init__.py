"""Known security problems in public packages, checked on this computer.

* `data`:     what the list says: its entries, one registry at a time
* `kept`:     the list on this computer, and how old it is
* `download`: gets the list once a day, and refuses one whose checksum is wrong
* `match`:    which entries cover a version, and the lowest version that none covers
* `versions`: which of two versions is newer (`maven_versions` for Maven's own order)

The list is made every night by tools/advisories from https://osv.dev, and published as a file
of a GitHub release. The download is the same for everyone: it says nothing about you or your
code. Your packages are compared with it here.
"""

from deprecify.advisories.data import Advisory, Book
from deprecify.advisories.download import get
from deprecify.advisories.kept import SecurityList
from deprecify.advisories.match import affecting, lowest_fix

__all__ = ["Advisory", "Book", "SecurityList", "affecting", "get", "lowest_fix"]
