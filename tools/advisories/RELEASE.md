This isn't a version of Deprecify. It holds the list of known security problems that
`deprecify audit` and the dashboard download once a day. A job makes it again every night
([advisories.yml](https://github.com/Deprecify-Labs/deprecify/blob/main/.github/workflows/advisories.yml)).

`latest.json` names the newest file and its SHA-256.

The data comes from [OSV.dev](https://osv.dev): the
[GitHub Advisory Database](https://github.com/github/advisory-database) and the
[PyPI Advisory Database](https://github.com/pypa/advisory-database), both under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and OpenSSF's
[Malicious Packages](https://github.com/ossf/malicious-packages) under Apache 2.0. Deprecify keeps
the name, versions, seriousness, title and date of each entry, and leaves out the rest.
