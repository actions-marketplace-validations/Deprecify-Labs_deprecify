# Contributing to Deprecify

Thanks for helping! Issues and small pull requests are the most useful contributions right now.
Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). How the code fits together is
in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Set up

```bash
git clone https://github.com/Deprecify-Labs/deprecify.git
cd deprecify
uv sync
uv run pytest
```

Optional but recommended: pre-commit hooks.

```bash
uv tool install pre-commit
pre-commit install
```

`pre-commit install` sets up two hooks:

- **On commit:** whitespace and line-ending fixes; YAML, TOML and JSON checks; merge-conflict markers, large files and private keys; `uv.lock` in sync with `pyproject.toml`; Ruff lint and format; spelling (codespell); secret scanning (gitleaks).
- **On push:** the test suite, which takes about a minute.

To run every hook on every file: `pre-commit run --all-files`. CI runs exactly that on every pull request, plus `pre-commit run gitleaks-history --hook-stage manual --all-files`, which scans the whole git history for secrets (the commit hook only sees what you're committing).

## Add a new API

Providers live in one file per category in
[`src/deprecify/known_apis/`](src/deprecify/known_apis) (`ai_models.py`,
`payments.py`, `messaging.py`, `cloud.py` and others). To add one, add two things
to the right file:

1. A `provider(...)` line in `PROVIDERS`: its registry name, display name,
   category, API base URLs (space-separated, so raw HTTP calls are found in every
   language) and, if it has one, the page where it announces deprecations.
2. One line in `APIS` per ecosystem its SDK ships in:
   - `py("provider", "pypi-package", "import_name")` for Python
   - `npm("provider", "npm-package")` for JavaScript/TypeScript (the package name is also the import path)
   - `mvn("provider", "group:artifact", "java.package")` for Java (Maven or Gradle)

Pick import names and Java packages that only the SDK uses: a generic module
name such as `square` would match a project's own `square.py`. Then add a test
in `tests/test_python_scanner.py`, `tests/test_javascript_scanner.py` or
`tests/test_java_scanner.py`, and check `deprecify apis NAME`.

## Add a deprecation

Entries live in one TOML file per provider in
[`src/deprecify/deprecations/data/`](src/deprecify/deprecations/data). [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#knowledge-base-entry-format)
shows a full entry. The rules:

- **Cite the provider's own page** in `source`: its deprecation page, changelog,
  migration guide or package registry notice. Blog posts about it don't count.
- **Use the provider's exact dates and IDs.** `announced` and `sunset` are TOML
  dates. Leave `sunset` out when the provider gives none, and say so in `notes`.
- **Say how to find affected code**, with any of: `symbols.pypi`, `symbols.npm`,
  `symbols.maven` (call-site patterns in the scanner's notation; run
  `deprecify scan --all` on a snippet to see it), `symbols.http` (endpoint URLs),
  `models` (model IDs) or `sdks` (every use of the SDK).
- **Add `examples`** for every language you give symbols or `sdks` for, and
  `safe` code that must not match (usually the replacement). The test suite runs
  both through the real scanner.
- Model IDs that other hosts also serve (`qwen/...`, `meta-llama/...`) need
  `shared_ids = true`, so they only count in files that use the provider.
- When a retired model has one named replacement, add it under `[deprecation.replacements]`. When the
  provider names several for the same use, list them under `[deprecation.options]`, best match first.
- When a provider says which SDK release removed something, add
  `removed_in.pypi = "1.0.0"` (or `.npm`, `.maven`): findings then tell users with a
  lockfile whether their code fails now or when they upgrade. `versions.pypi =
  ">=0.27, <1.0"` limits an entry to the SDK versions it's about.

Run `uv run pytest tests/test_knowledge_base.py` to check your entries, and
`deprecify deprecations --provider NAME` to see them.

Then update the website's timeline and numbers, which a test keeps equal to the knowledge base:

```bash
uv run python tools/website_data.py    # and the counts in website/src/config.ts
```

## Add or correct a check

| What it finds | Where it is |
|---|---|
| Kinds of secret key | `src/deprecify/yourcode/keys.toml`: how a key of that kind looks, and the page that says how to change it |
| Queries, certificates, workflows | `src/deprecify/yourcode/`, one module for each language, and the words in `rules.toml` |
| What a licence allows and asks | `src/deprecify/licences/` |
| Old versions of Python, Node.js and Java | `src/deprecify/runtimes/`, from each project's own schedule |
| Groups in the package chart | `src/deprecify/packages/groups.toml` |

A check ships only when at least 95 of 100 of its answers on public code are right, read by hand. Add
the wrong ones as tests. When it can't be sure, it says nothing, or *unknown*.

**A wrong answer** is as useful as code: use the form *A wrong or missing result*.

## The dashboard and the website

Both use one theme, `src/deprecify/theme/theme.css`. The dashboard has no build step: change a file in
`src/deprecify/ui/static/`, start `deprecify ui` again, and look. The website is in
[`website/`](website/README.md). When the dashboard looks different, take its pictures again:

```bash
uv run tools/dashboard_images.py             # every screenshot, in website/public/shots/
uv run python tools/brand_images.py          # the README's top picture and diagram, and the share picture
```

A change that people see should also work by keyboard and be easy to read:
[what to check](ACCESSIBILITY.md#contributor-expectations).

### Reviewing a changelog-watch pull request

Every morning a workflow reads each provider's deprecation page (or a plain copy of it, listed in
`tools/changelog_watch/sources.py`) and, when it finds new model IDs, API paths or dates still to
come, opens or updates one pull request that refreshes `watch/facts/` and lists what's new. Each
new date comes with a drafted entry and the sentence it came from. Read the quote, open the page,
and decide whether it's a deprecation: many aren't (a menu that looks different, a blog post).
Finish the drafts that are, on that branch, and delete the rest. Pushing your changes starts CI.
If nothing needs an entry, merge the facts update on its own so the next run compares against it.

A page the watcher can't read opens an issue, "The deprecation watcher can't read some pages".
Give it a plain source in `sources.py`, or move it to `BY_HAND` if none exists.

To run it by hand: `uv run python -m tools.changelog_watch.watch --report watch-report.md`.

To try entries without changing Deprecify, put them in your own TOML file and
pass it with `deprecify check --kb my-deprecations.toml`.

## Code layout

Each Python module in `src/` stays at or under **100 lines**, which a test checks, and no function has more
than 10 branches, which Ruff checks. When a module grows past that, split it by what it does. The language
scanners show the pattern: one visitor class built in layers, one per file, where each layer only calls the
layers below it.

## Before opening a pull request

```bash
uv run ruff check .
uv run ruff format .
uv run pytest
```

Never commit API keys or tokens. Keep secrets in a local `.env` file, which is git-ignored.

## Releases

Every merge to `main` that changes the package is released to PyPI on its own
(`.github/workflows/release.yml`). Nobody edits a version number:

- The version comes from git tags. The workflow takes the newest `vX.Y.Z` tag and raises the
  patch number (2.0.0 → 2.0.1), tests and builds that version, publishes it to PyPI, then
  creates the tag and a GitHub Release listing the merged pull requests.
- Put `[minor]` or `[major]` in the pull request's title for a bigger step (2.0.1 → 2.1.0, or
  → 3.0.0), or `[skip release]` for none. The merged commit's message counts too. Merges that
  change only the website, docs or benchmarks are not released: what counts as the package is
  `SHIPPED` in `tools/release.py`.
- To release by hand, use **Actions → Release → Run workflow** and choose the step.
- The website deploys from `main` through Cloudflare Pages, separately.

Between releases, a local build reports a development version such as `2.0.1.dev3`.
