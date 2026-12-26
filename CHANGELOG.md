# Changelog

The highlights of each version. Every release has its own notes, with the pull requests in it, on
[GitHub Releases](https://github.com/Deprecify-Labs/deprecify/releases). Versions follow
[Semantic Versioning](https://semver.org/): what scripts and workflows rely on stays the same until 3.0, and
the [guide](docs/GUIDE.md#what-20-promises) says exactly what that covers.

## 2.0.1

- **Keys inside web addresses are hidden.** Telegram and Discord put a secret key in the address itself, as in
  `api.telegram.org/bot<key>/getMe`. 2.0.0 and older versions showed that address in full, in `scan`, `audit`
  and saved reports. If you shared a report of a project that has such an address, make a new key. Discord
  webhooks are now also found as keys, the 22nd kind.
- **A damaged version number can't freeze a scan.** A very long one in a manifest could take minutes to read.
- **[Accessibility](ACCESSIBILITY.md)**: what we aim for, what is tested, what doesn't work well yet, and how to
  tell us.

## 2.0.0

Version 1 found API shutdowns. Version 2 audits your whole project: shutdowns, unsafe packages, licences, old
and unused packages, and risky lines in your own code. Everything is in one dashboard on your own computer,
with **Fix it** beside each problem. It is free, there is no account, and your code never leaves your machine.

**Coming from version 1?** Nothing that 1.0 promised has changed, so your scripts and workflows keep working:
[what is different](docs/GUIDE.md#coming-from-version-1).

### The dashboard

- **New, and part of every install** (`deprecify ui`): a health score out of 100, every problem in one list
  with the code beside it, and search with ⌘K. Light and night colours.
- **Fix it**: one click makes the change on a copy of your last commit, updates the lockfile, runs your tests
  before and after in a container, and shows every file in red and green. Save it to a new branch and copy the
  pull request's title and description. Your own files and branch aren't touched.
- **Will it break?** compares two versions of a package and names the lines of your code that use something the
  new one no longer has. The packages are read, never run.
- **Every package in one chart**: your app in the middle, the packages you chose, and what they bring in,
  coloured by health or by licence. Also as a graph and a list.
- **Code map**: every file as a box, coloured by its worst problem.
- **Fix plan** says what to fix first, with your score after each step. **History** shows how the score moved,
  and what is new, gone or more serious.
- **Ignore a problem** for a while or until it changes, with a reason. It is saved in `deprecify.toml`, in your
  repository, so your team shares it.
- **Share** the whole dashboard as one HTML file that loads nothing from the web, without code in it unless you
  choose that.

### What it finds

- **Security problems** in your packages, checked on your computer against a list that is downloaded once a
  day: how serious each is, the version that fixes it, which files import the package, what brings it in, and
  whether the upgrade breaks something we know of. Harmful packages are always critical. The download says
  nothing about you or your code, and Settings can turn it off.
- **Your own code**: secret keys written in a file (never shown in full), database queries built from what a
  user sends, certificate checks that are switched off, and GitHub workflows that strangers can use or that run
  code which can change. Each check was right at least 95 times in 100 on public code.
- **Licences**: what each one lets you do and asks of you, for the way your app is used, with your own rules in
  `deprecify.toml`. `deprecify notices` writes the notices file to ship with an app.
- **Old and unused packages**, and versions of Python, Node.js and Java that get no more security updates.

### In the terminal, in CI and in your editor

- **`deprecify audit`**: everything the dashboard finds, as text, JSON, SARIF, Markdown or HTML, with
  `--fail-on` for CI. `--since` compares with an earlier report and counts only what is new.
- **GitHub Action**: `audit: true` checks everything, on every pull request and every morning, with one comment
  that says what is new and what is fixed. Off unless you ask for it.
- **AI assistants** can ask for the whole audit (`audit_repository`), and about a package before they add it
  (`check_package`): whether it exists, is harmful, is unsafe, and its licence.
- **The Docker image** keeps the history in `/data`.

### Better fixes

- When a provider names several new models for a retired one, you choose.
- An app without a build system can be tested: only what it needs is installed, as uv does it. Before,
  `migrate --verify` stopped when such an app had two folders of code.
- A test run says *Not tested* when it can't reach the change: Python tests for an npm package, or a package
  that wasn't there while the tests ran.
- The openai 0.x to 1.x recipe writes a client that also starts without an API key, as 0.x did. The newest
  openai versions refuse an empty one.
- `migrate` finds requirements with a dash in the name, such as `slack-sdk`, however they are spelled. In the
  AWS SDK for Java recipe, files that share a client move together or not at all. A file that isn't UTF-8 text
  is left alone.
- `migrate --format markdown` says why again when it replaces a model, and names only what it changed.

### The website and the documents

- **A new website** in the same look: the [whole dashboard on an example](https://deprecify.pages.dev/try) with
  nothing to install, [twelve open-source projects](https://deprecify.pages.dev/explore) checked every week, and
  the [whole guide](https://deprecify.pages.dev/docs/guide) with pictures.
- [How accurate it is](benchmarks/RESULTS.md), counted again on 57 open-source projects, with every answer that
  was read by hand.

## Version 1

- **[1.0.0](https://github.com/Deprecify-Labs/deprecify/releases/tag/v1.0.0)** (19 December 2026): stable.
  Commands, options, exit codes, JSON and SARIF fields and the Action's inputs keep working. Easier to install
  on every system, and `python -m deprecify`.

## Before version 1

- **[0.10.0](https://github.com/Deprecify-Labs/deprecify/releases/tag/v0.10.0)** (18 December 2026): 153
  deprecations from 19 providers, read again every day. Tested on Linux, macOS and Windows. `migrate --apply`
  writes all of the changes or none.
- **[0.9.0](https://github.com/Deprecify-Labs/deprecify/releases/tag/v0.9.0)** (16 December 2026): the first
  version on PyPI, with `scan`, `check`, `diff`, eight tested recipes in `migrate`, a first dashboard, the GitHub
  Action, the MCP server, `agent-check` and migration kits.
