# The Deprecify guide

All of version 2: the dashboard, what it finds, and every command. To start, the
[README](../README.md) has a 30-second example, and the [website](https://deprecify.pages.dev/try) has
the dashboard on an example project. How it works inside is in [ARCHITECTURE.md](ARCHITECTURE.md), and
what it can't do yet in [LIMITATIONS.md](LIMITATIONS.md).

The pictures and most of the output here are of that example, a small support bot with every kind of
problem. Its packages, their problems and all the dates are real. Its code, its company and its key are
made up.

## Install

You need Python 3.12 or newer, and pipx or uv:

```bash
pipx install deprecify        # or: uv tool install deprecify
```

Both make `deprecify` available in every folder.

**No pipx?** It doesn't come with Python. Install it once, then open a new terminal:

| System | Command |
|---|---|
| macOS | `brew install pipx && pipx ensurepath` |
| Ubuntu, Debian | `sudo apt install pipx && pipx ensurepath` |
| Windows | `py -m pip install --user pipx && py -m pipx ensurepath` |

Or skip installing with [uv](https://docs.astral.sh/uv/getting-started/installation/), which
also fetches Python 3.12+ if you don't have it: `uvx deprecify ui`

With pip, install it inside a virtual environment; outside one, Homebrew, Debian and Ubuntu stop pip with
`externally-managed-environment`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install deprecify
```

AI fixes (`ai`) and the MCP server (`mcp`) are optional extras. Name every one you want, because
uv and pipx replace the whole install:

```bash
uv tool install "deprecify[ai,mcp]"
pipx install --force "deprecify[ai,mcp]"        # --force: if it's already installed
python -m pip install "deprecify[ai,mcp]"       # in the virtual environment
```

Everything else comes with every install, the dashboard too.

## The dashboard: `deprecify ui`

In your project's folder:

```bash
deprecify ui
```

It starts a server on `127.0.0.1:8787`, which answers only to your computer, and opens your browser. The
page appears at once and fills in when the scan finishes: a few seconds for a repository of 1,000 files.

![The Overview: a score of 50 out of 100, how it moved in the last 90 days, and the first problems to fix](../website/public/shots/overview.webp)

The **Overview** has a health score out of 100, how it moved, and the first five things to fix. ⌘K or
Ctrl+K searches pages, services, packages, files and problems, and the arrow keys move through a list.

### Problems

Shutdowns, security problems, your own code and the rest are in one list, the most urgent first, with
filters by seriousness and type. Click one to see what happens and when, the code around each place, what
to use instead, and what fixing it does to the score.

![The Problems page: GPT-4o shuts down, with the three lines that use it, the replacement and a Fix it button](../website/public/shots/shutdown.webp)

### Packages

Everything your app is built on, as rings: your app in the middle, then groups, the packages you chose,
and what those bring in. A bigger slice is used by more of your files. Click to zoom in, and colour it by
health or by licence.

![The Packages page as rings: the app in the middle, then the packages it chose, then what they bring in](../website/public/shots/packages.webp)

The same packages are there as a list, and as a graph that shows what needs a package and what it needs.
*Services* has what your code talks to, and every deadline in order.

![The graph of requests: three packages need it, and it needs four, three of them with a security problem](../website/public/shots/graph.webp)

### Code map

Every file as a box. A bigger box has more code, and its colour is the worst problem in it. Click a folder
to go in, and a file for its problems.

![The code map: every file as a box, coloured by its worst problem](../website/public/shots/map.webp)

### Fix plan

The same problems in the order to fix them: what fails now, the quick fixes, the bigger changes, and what
a person has to decide, with your score after each step.

![The Fix plan: stop what is failing, then take the quick fixes, with the score after each step](../website/public/shots/plan.webp)

### History

The score over 30 days, 90 days or a year, and what moved it: the problems that are new, that went away, or
that became more serious. Open a day to see its list.

![The History page: the score over a year, and the days when it changed](../website/public/shots/history.webp)

### Fix it

**Fix it** makes the change for a problem, or for a whole step of the fix plan, and shows every
changed file with the added lines in green and the removed ones in red.

![The Fix it page: five changed files in red and green, and the example's own 11 tests passing before and after](../website/public/shots/fix.webp)

1. **It works on a copy of your last commit.** Your files, your branch and your staged work are never
   touched, and unsaved work isn't part of the change: the page says how many files that is.
2. **It makes the change** with the [recipes below](#deprecify-migrate-fix-it-with-tested-recipes),
   or by raising the package's version where your manifest asks for it. When a provider names several
   new models, you pick one first. The lockfile is updated by your own package manager, in a
   container.
3. **It looks at the changed copy again.** A problem that is still there, or that is only fixed in some
   places, is named under *For you to do*.
4. **It runs your tests** before and after, in the container and with no internet. There are three
   answers: *Your tests pass*, *It breaks your tests*, with the names of the tests, and *Not tested*,
   with the reason: no Docker, no tests, or tests that can't reach the change, such as Python tests
   for an npm package. It never says that a change is safe.
5. **Save to a new branch** adds one commit on a branch such as `deprecify/upgrade-jinja2-to-3-1-6`.
   Your own hooks don't run. Then the page gives you the command to push it, a title and a
   description, and you open the pull request yourself. In a folder without Git you get a patch for
   `git apply`.

| | What it can change |
|---|---|
| **Versions** | `requirements*.txt`, `pyproject.toml` (Poetry too), `setup.py`, `setup.cfg`, `Pipfile`, `package.json`, `pom.xml`, Gradle scripts and `libs.versions.toml` |
| **Lockfiles** | `uv.lock`, `poetry.lock`, `package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml` and `yarn.lock` (Yarn 1 and later). For `Pipfile.lock`, `pdm.lock` and files that pip-compile writes, you get the command to run |
| **Code** | What the eight recipes cover, and any retired model with a named replacement |

Lockfiles and tests need [Docker](https://www.docker.com/) to be running, or
[OrbStack](https://orbstack.dev/) on a Mac. Without it you still get the change, marked *Not tested*,
and the command for the lockfile. Your package manager uses the internet to install packages, as it
does when you run it yourself. The tests never do. Install scripts are off while a lockfile is updated.

### Will it break?

On the page of a problem that needs a newer version, **Compare the two versions** reads the old and
the new package, and looks for every name that your code uses. The answer is *It breaks 9 lines of
your code*, with those lines, or *All 7 names your code uses are still there*. The packages are read
in memory, never installed or run.

### The health score

A critical problem costs 8 points, a high one 4, a medium one 2 and a low one 1. It costs a quarter
of that when it is only in tests, examples or docs, in a package that is only for development, or in
one that another package brings in. A harmful package always costs all of it. All medium problems
together cost at most 40, and all low ones at most 10. The score is `100 × e^(−points / 100)`, rounded:
it falls fast at first and slower after, so every fix raises it. It is 100 only when nothing was found.

| | Critical | High | Medium | Low |
|---|---|---|---|---|
| **A shutdown** | already off, or within 30 days | within 90 days | later | no date yet |
| **Removed from an SDK** | the version you use no longer has it | no version is pinned | the version you pin still has it | |
| **An SDK that loses support** | | already, or within 30 days | within 90 days | later |
| **A security problem** | as its public notice says, and every harmful package | as its notice says | as its notice says, or not rated yet | as its notice says |
| **Your own code** | a secret key | a query built from what a user sends, a workflow that runs text from anybody | a certificate check that is off, an action that follows a branch | an action that follows a tag |
| **An old language version** | | support has ended | within 90 days | within 180 days |
| **A licence** | | *Conflict* | | *Needs a look* |
| **A package** | | | | far behind, or never used |

### Ignore a problem

**Ignore** hides a problem for 30 days, 90 days or until it changes, with your reason. It is written
to `deprecify.toml` in the repository, so your team shares it, and you can edit that file yourself:

```toml
skip = ["tests/fixtures"]          # folders and files the dashboard doesn't read

[[ignore]]
problem = "shutdown:openai-models-2027-01-14"
reason = "We replace it in January"
until = 2027-01-10
```

The dashboard follows this file. `deprecify check` and the GitHub Action don't, so a check that
fails today can't be silenced by accident.

### Settings

What may use the internet, folders to skip, ignored problems, your own key for AI fixes, and the colours:
light, night, or the same as your computer.

![The Overview in its night colours](../website/public/shots/night.webp)

### Share it

**Share** saves everything on these pages as one HTML file, for a manager or a customer. It opens in any
browser and loads nothing from the web. There is no code in it unless you choose *With code*, and secret
keys stay hidden either way. In the terminal: `deprecify audit -o report.html`, with `--with-code` to add
the code.

`deprecify ui report.json` opens a report saved as JSON in the same dashboard. Nothing in it can change, and
it holds file names and line numbers, never code.

### What stays on your computer

Each scan saves the day's score and the names of the problems, never code, so History can show how
the score moved. They are in `~/.local/share/deprecify` (on Windows, `%LOCALAPPDATA%\deprecify`;
set `DEPRECIFY_DATA` to move it), with your settings and what the registries answered.

It is built to be safe to leave running:

- It listens on `127.0.0.1` only. A new access token is printed each time, in
  the part of the address after `#`, so browsers don't send it to servers or keep it
  in logs. Every data request needs it in an `Authorization` header, never a cookie,
  so other sites open in the same browser can't use it.
- Requests for any other host name are refused, which stops DNS rebinding. A
  strict Content Security Policy allows only the page's own script and styles,
  and every value from your code is shown as text, never as HTML.
- Code is only shown around the places the scan reported. In `.env` and other
  settings files, only the matching line is shown, so a key on the next line stays
  hidden.
- Nothing about you or your code is sent anywhere: no telemetry, no AI calls, no fonts or scripts
  from the web. It uses the internet for two things, and Settings can turn off each: it downloads the
  [daily security list](#security-problems), and it
  [asks the public registries](#what-it-asks-the-registries) about your packages by name. When you
  click **Fix it**, your own package manager installs your packages in a container, from the registries
  your project uses.
- Tests run in a container without your settings, keys or `.env` files, and with no internet.

### For a team

To share the dashboard with your team, run it with `--host 0.0.0.0` and a password of 12
characters or more, behind HTTPS. The [`Dockerfile`](../Dockerfile) does this for a
mounted repository, as a non-root user with the locked dependencies:

```bash
docker build -t deprecify .
docker run --rm -p 127.0.0.1:8787:8787 -e DEPRECIFY_UI_PASSWORD \
  -v "$PWD:/repo:ro" -v deprecify-data:/data deprecify
```

The repository is read-only there. **Fix it** still shows each change, as a patch to download, and
to ignore a problem you edit `deprecify.toml` in the repository itself. `/data` keeps the history.
Everybody uses the same password, so give it only to people who may read the code.

## What it finds

Six kinds of problem. They are the same in the dashboard, in `deprecify audit`, in the GitHub Action, and
for your AI assistant.

### API shutdowns

Calls, endpoints and AI models that have stopped, or have a date when they will. The 153 that Deprecify
knows [come with it](#what-deprecify-check-knows), each with a link to the provider's own notice. They are
looked for in your code, and in settings files such as `.env` and `config.yaml`. You can
[add your own](#what-deprecify-check-knows).

### Security problems

For every package with a known security problem you see how serious it is, the version that fixes
it, the files that import it, and what brings it in when you didn't ask for it yourself.

![A security problem: 32 known problems in axios, the version that fixes them, and whether the upgrade breaks something](../website/public/shots/security.webp)

Versions come from your lockfiles: `uv.lock`, `poetry.lock`, `Pipfile.lock`, `package-lock.json`,
`npm-shrinkwrap.json`, `yarn.lock`, `pnpm-lock.yaml` and Gradle's `gradle.lockfile`. Without one, only
packages that a manifest pins to one exact version can be checked, and the dashboard says how many
couldn't be.

- **Harmful packages**, which were published to attack whoever installs them, are always critical.
- **Will it break?** has three answers. *Lines that use it*: the upgrade passes a removal that
  Deprecify knows, and your code uses what was removed. *No break found*: it is a small step by its
  version number, and it passes no removal that we know of. *We can't tell*: anything else. It never
  says that an upgrade is safe: only your tests can.
- **Used in your code** means that a file imports the package. It doesn't mean that your code
  reaches the weak part: the public data almost never says which part that is.

The list of known problems is downloaded once a day, about 4 MB, from
[a release of this repository](https://github.com/Deprecify-Labs/deprecify/releases/tag/advisories),
and the check runs on your computer. **The download is the same for everybody, and says nothing
about you, your code or your packages.** Its SHA-256 is checked before it is used. Without the
internet, the list from before is used, and after three days Deprecify says how old it is.
`--offline`, or the switch in the dashboard's Settings, turns the download off. For computers that
are never online, put the release's two files in a folder and set `DEPRECIFY_ADVISORIES` to it.

The data comes from [OSV.dev](https://osv.dev): the GitHub Advisory Database, the PyPI Advisory
Database and OpenSSF's Malicious Packages. It covers PyPI, npm and Maven, from every year.

### Your own code

Five checks look at the code you wrote. They are few on purpose: a check that was wrong more than 5
times in 100 on public projects isn't in here.

![A problem in your own code: a database query built from what a user sends, with the line, what can happen and how to write it instead](../website/public/shots/code.webp)

| What it finds | How serious |
|---|---|
| **A secret key written in a file**, of 21 kinds: AWS, GitHub, OpenAI, Anthropic, Stripe, Slack, private keys and more | Critical |
| **A database query built from what a user sends**, in Python, JavaScript, TypeScript and Java | High |
| **A GitHub workflow that runs text from anybody**, such as an issue's title, as a command | High |
| **A certificate check switched off**, such as `verify=False` | Medium |
| **An action in a workflow that its owner can change**: one that follows a branch, or a tag | Medium, or low for a tag |

- **A key is never shown in full**: not on the page, in a report, in a log, to an assistant, or in a
  pull request. You see its first letters, the part that every key of its kind shares.
- Keys are looked for in the files that Git has, so a `.env` that Git ignores is fine. An example key
  such as `AKIA…EXAMPLE`, and a browser key that is meant to be public, aren't reported.
- Tests do these things on purpose, so they are left out, except for a key that is real for certain.
- A setting that somebody can choose, such as `if insecure:`, isn't reported. Neither is a line of code
  with `# nosec` or `nosemgrep` on it. A secret key is, whatever its line says.

**When you find a key:** make a new one, and switch the old one off, first. Taking it out of the file isn't
enough, because Git remembers every version of it.

### Old and unused packages

![An old package: openai is three main versions behind, with the lines that an upgrade breaks](../website/public/shots/outdated.webp)

- **Far behind:** a package you chose whose newest version has another first number (or, before
  1.0, another second one). That is when packages say that things may break. Smaller steps are shown
  as *Behind* on the Packages page and aren't a problem.
- **Old languages:** a version of Python, Node.js or Java that gets no more security updates, or
  soon won't. Your version comes from files such as `.python-version`, `.nvmrc`,
  `package.json`, `pom.xml`, a `Dockerfile` and your workflows, and each date comes from that
  project's own page.
- **Never used:** a package your manifest asks for that no file imports or names. Tools that you run,
  plugins, type packages and packages that another one needs beside it are recognised. **Fix it**
  takes it out, with the same tests as any other change. For Python and JavaScript.

### Licences

Every package comes with terms. The **Licences** page says what each licence lets you do, what it asks
of you, and one of three answers: *Allowed*, *Needs a look* or *Conflict*. The answer depends on one
question: **Who uses your app?** Only your team, people on your website, or people who install it. Until
you answer, Deprecify guesses *people on your website*.

![The Licences page: who uses your app, and each package with its licence, what brought it in, and the answer](../website/public/shots/licences.webp)

Your answer, and your own rule for a licence (`allow`, `review` or `block`), are saved in
`deprecify.toml`:

```toml
[licences]
audience = "install"               # team, website or install

[licences.rules]
"MPL-2.0" = "allow"
```

Packages that are only for development aren't in your app, so their licences are allowed unless your
own rule says otherwise. A package that names no licence is shown as *Unknown*, never guessed.
`deprecify notices -o NOTICES.txt` writes the file of names and licence texts that most licences ask you to
ship with an app; install your packages first, so that the texts are there. **This is a guide, not
legal advice.**

### What it asks the registries

To know the newest versions and licences, `audit` and the dashboard ask PyPI, npm and Maven Central
about your packages, **by name and version**, as your package manager does when it installs them.
Nothing else is sent. Answers are kept on your computer: a version's licence for good, and the newest
version for a day. Packages from a private registry, a Git address or a folder are never asked for.
`--offline`, or the switch in Settings, turns this off, and everything else still works.

## `deprecify audit`: everything, in the terminal

`deprecify audit` finds what the dashboard finds: a health score out of 100, then every problem with the
most urgent first.

```text
Read 16 files (14 Python, 2 TypeScript) in /home/you/support-bot

Health score: 50 of 100.

CRITICAL (5)
  ✖ GPT-4o, GPT-4o mini, GPT-4.1 and GPT-4.1 mini shut down on the OpenAI API
    shutdown · OpenAI · 20 days left
    After 14 January 2027, these calls stop working.
    3 lines use it. That works until the day it goes.
    Use instead: gpt-6-luna.
    Source: https://developers.openai.com/api/docs/deprecations
      config.yaml:2  gpt-4o
      config.yaml:5  gpt-4o-mini
      support_bot/answers.py:22  gpt-4o

HIGH (7)
  ▲ 32 known security problems in axios
    security · axios · Fix ready
    The most serious: axios Vulnerable to Full Man-in-the-Middle via Prototype Pollution Gadget in config.proxy (rated high).
    No break found. It's a small step by its version number, and it passes no removal that we know of. Your tests can say more.
    Upgrade axios to 1.22.0 or later.
    Your version: 1.6.7
    Fixed in: 1.22.0
    Used in your code: 1 file imports it
      web/src/api.ts:1  import axios
      web/package-lock.json:26  axios 1.6.7
```

(Shortened.) `--fail-on high` ends with exit code 1 when a problem is that serious or worse, for a check in
CI. `-o report.html` saves the whole dashboard as one page, `--json` writes the report that
`deprecify ui report.json` opens, and `--format sarif` is for GitHub code scanning. `--since` compares with an
earlier report and says what is new.

## `deprecify check`: only API shutdowns

Quick, and always offline:

```bash
deprecify check .
```

```text
Checked 16 files (14 Python, 2 TypeScript) in /home/you/support-bot
against 153 deprecations, as of 25 Dec 2026.

OVERDUE (2)
  ✖ Module-level API classes such as openai.ChatCompletion were removed in openai 1.0
    openai · removed 6 Nov 2023 (1145 days ago)
    Your version: openai 0.28.1 (uv.lock): works with the version you pin, and breaks when you upgrade to 1.0.0 or later
    Replace with: Create a client and call its resources: client = OpenAI(); client.chat.completions.create(...).
    Source: https://github.com/openai/openai-python/discussions/742
      support_bot/answers.py:12  openai.ChatCompletion.create
      support_bot/answers.py:21  openai.ChatCompletion.create
      support_bot/triage.py:11  openai.ChatCompletion.create
      support_bot/triage.py:21  openai.Embedding.create
  ✖ Slack's files.upload method is sunset
    slack · shutdown 12 Nov 2025 (408 days ago)
    Your version: slack-sdk 3.27.1 (uv.lock)
    Replace with: files.getUploadURLExternal and files.completeUploadExternal: files_upload_v2 (Python), uploadV2 (Node.js), FilesUploadV2Request (Java).
    Source: https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay
      support_bot/notify.py:10  slack_sdk.WebClient().files_upload

WITHIN 30 DAYS (1)
  ▲ GPT-4o, GPT-4o mini, GPT-4.1 and GPT-4.1 mini shut down on the OpenAI API
    openai · shutdown 14 Jan 2027 (in 20 days)
    Replace with: gpt-6-luna.
    Source: https://developers.openai.com/api/docs/deprecations
      config.yaml:2  gpt-4o
      config.yaml:5  gpt-4o-mini
      support_bot/answers.py:22  gpt-4o

3 deprecations affect this code: 2 overdue, 1 within 30 days.
```

In CI, fail the build and upload the results to GitHub code scanning:

```bash
deprecify check . --fail-on soon --format sarif --output deprecify.sarif
```

## `deprecify scan`: which APIs your code uses

```bash
deprecify scan .
```

```text
Scanned 16 files (14 Python, 2 TypeScript) in /home/you/support-bot

● openai (Python)  [openai==0.28.1 (pyproject.toml), locked 0.28.1 (uv.lock)]  4 uses
    support_bot/answers.py:3  import openai
    support_bot/answers.py:12  openai.ChatCompletion.create
    support_bot/answers.py:21  openai.ChatCompletion.create
    support_bot/triage.py:3  import openai
    support_bot/triage.py:11  openai.ChatCompletion.create
    … and 1 more (use --all to show)
● slack (Python)  [slack-sdk==3.27.1 (pyproject.toml), locked 3.27.1 (uv.lock)]  2 uses
    support_bot/notify.py:5  from slack_sdk import WebClient
    support_bot/notify.py:9  slack_sdk.WebClient
    support_bot/notify.py:10  slack_sdk.WebClient().files_upload
● stripe (Python)  [stripe==9.5.0 (pyproject.toml), locked 9.5.0 (uv.lock)]  2 uses
    support_bot/refunds.py:3  import stripe
    support_bot/refunds.py:5  stripe.api_key
    support_bot/refunds.py:11  stripe.Refund.create
```

Each API is listed with the version your manifest declares (and the one your lockfile pins, if
there is one) and every place your code uses it. Imports are listed but not counted as uses. A
repository can mix Python, JavaScript/TypeScript and Java; each language's use of an API is
listed on its own, because each SDK has its own versions and deprecations.

## `deprecify migrate`: fix it, with tested recipes

`deprecify migrate .` shows, as a unified diff, what each recipe would change in the code
that `check` flags, and lists what it left for a person to decide. `--apply` writes the
changes. Python rewrites go through [LibCST](https://github.com/Instagram/LibCST), and
JavaScript, TypeScript and Java ones edit tree-sitter's tree in place, so formatting and
comments stay as they were. A JavaScript or Java file is moved as a whole or not at all: if
something in it has no rewrite, it stays as it was, and the notes say what.

| Recipe | What it changes |
|---|---|
| `openai-python-v1` | openai 0.x to 1.x. `openai.ChatCompletion.create(...)` becomes `client.chat.completions.create(...)`, with one client per file made from the module settings 0.x used. `resp["choices"][0]["message"]` becomes `resp.choices[0].message` for names that hold a response, streams included. `openai.error.*` moves to the top level under its new names (`Timeout` is `APITimeoutError`), keeping local aliases. Per-call `api_key=` becomes `client.with_options(...)`, and `request_timeout` becomes `timeout`. Tests follow: `patch("app.openai.ChatCompletion.create")` patches the 1.x resource class, and fake responses are built with `openai.types` classes. The requirement moves to `openai>=1,<2.34`: from 2.34 on, a client can't be made without a key, and the recipe makes one when the module is imported (so tests that mock the calls run without a key). Azure configurations, `acreate` with runtime settings and removed endpoints are reported, not guessed |
| `openai-node-v4` | openai (Node) v3 to the current client. `new OpenAIApi(new Configuration({ apiKey }))` becomes `new OpenAI({ apiKey })` (`basePath` is `baseURL`), in ESM and CommonJS; `openai.createChatCompletion(req)` becomes `openai.chat.completions.create(req)`, and the positional methods (`createTranscription(file, model)`) get one request object. v3 returned axios responses: `res.data.choices` becomes `res.choices` and `const { data } = await ...` becomes `const data = await ...`. In the `catch` around them, `error.response.status` becomes `error.status` and `if (error.response)` becomes `error instanceof OpenAI.APIError`. v3's types (`ChatCompletionRequestMessage`) become `OpenAI.Chat.*`. The requirement moves to `openai@^6.0.0` (7 needs Node.js 22). Removed endpoints, axios options, mocks of v3's classes and the client's new need for a key at construction are noted |
| `aws-java-sdk-s3-v2` | AWS SDK for Java 1.x to 2.x, for S3: the client (`AmazonS3ClientBuilder` chains, `defaultClient()`, and the `new AmazonS3Client(...)` constructors AWS's own tool leaves, kept on us-east-1 as in 1.x), credentials providers, `putObject`, `getObjectAsString`, deletes, copies, listings and their getters, and the S3 and service exception types and getters. The dependency moves to `software.amazon.awssdk:s3` in `pom.xml` or Gradle, and 1.x stays alongside while any file still uses it. Files that share a client, or that catch its errors, move together or not at all |
| `model-ids` | A retired model ID becomes the one its provider names, wherever code or settings choose a model (`model="gpt-4o"`, `"model": ...`, `.model("gpt-4o")` in Java builders, `OPENAI_MODEL=` in `.env`), in any language. Only where the provider's notice names exactly one replacement (125 mappings, each checked against the notice's own text). Price tables and test expectations that merely mention a model are left alone |
| `langchain-classic` | LangChain 1.0: imports from the modules that moved (chains, retrievers, the hub and others) come from `langchain_classic` |
| `pinecone-v3-client` | `pinecone.init(...)` becomes a `Pinecone` client, and `pinecone.Index(...)` uses it |
| `slack-files-upload-v2` | `files_upload` becomes `files_upload_v2`, where it posts to one channel |
| `huggingface-repo-settings` | `update_repo_visibility` becomes `update_repo_settings` |

Each recipe names the knowledge-base entries it fixes and ships with fixtures in
[`tests/recipes/`](../tests/recipes): a small repository before and after, and the notes
it should leave. The OpenAI fixture's own tests are then run against the real openai
1.x SDK, with no API key. The Node fixture runs on openai 6 and 7 against a mock of
OpenAI's published API and type-checks with `tsc --strict`, and the AWS fixtures compile
against SDK 2.x and run against an S3 mock (opt-in tests).

Checked on a real project ([`benchmarks/migrate_real.py`](../benchmarks/migrate_real.py)):
scrapeghost, an open-source scraper whose maintainer moved it to openai 1.x by hand in
November 2023 and then needed six commits of fixes. At its last commit on 0.x, all 37 of
its own tests pass on openai 0.27.10; after `deprecify migrate`, with no edits by hand, all
37 pass on openai 1.109.1, with no API key set.

### `deprecify migrate --verify`: does it still work?

`--verify` runs the project's own tests before and after the migration, and only shows
and writes the changes that broke nothing:

1. It copies the repository twice to a temporary folder, without `.git`, virtual
   environments or secrets files (`.env`, `.netrc`, `.pypirc`), and migrates one copy.
2. It installs each copy in a Docker container, with network access, so dependencies
   can download: uv for Python; npm, Yarn or pnpm from the lockfile for JavaScript; Maven
   or Gradle for Java, which also fetch their test runners without running any test.
3. It runs the tests in a container with **no network**, no host environment variables,
   a read-only system and a non-root user: pytest under coverage.py; Jest, Vitest, Mocha
   or `node --test` with their own reports and coverage; JUnit under Maven or Gradle with
   JaCoCo's agent. The toolchain is the one most changed files are written in.
4. It compares the tests one by one. A test that passed before and fails after is new;
   tests that already failed don't count against the change.
5. If anything fails that passed before, it tests each recipe on its own, leaves out the
   ones that broke tests, and runs the tests again without them.

Every change it keeps gets a label:

| Label | Meaning |
|---|---|
| ✔ verified | nothing newly fails, and passing tests ran every changed function (coverage records which test ran each line). For JavaScript and Java, the tests ran every changed line that is code (coverage for the whole run) |
| ? needs review | nothing newly fails, but no passing test ran some of the change, no test passes at all, or the project has no tests |
| ✖ breaks tests | tests that passed before fail with it: not shown, not written, and the command exits with code 1 |

Tests that call the real API can run with `--mock openai=openapi.yaml` (Python projects, so
far): a mock server
built from the spec answers inside the container, and the OpenAI or Anthropic SDK is
pointed at it, so no key or network is needed. The real `openai` 1.x SDK parses its
answers to OpenAI's published spec into proper response objects. Run in Docker against
that spec, on projects whose tests call the API with nothing mocked in the test, a
migration that reads the response where it calls the API is *verified*, and one that
passes the response to a helper reading it as a dict is *breaks tests*.

Checked in Docker on small projects built for it: a migration that turns a test's fake
response into a 1.x object, which a helper then reads as a dict, is labelled *breaks
tests* and nothing is kept; with two recipes, only the one that broke a test is left out;
and a change no test calls is *needs review*, not *verified*.

### `--allow-llm`: AI fixes for what no recipe covers

> **Experimental.** Tested with a fake model and recorded runs, not yet against Anthropic's API, so its output and options may still change. See [LIMITATIONS.md](LIMITATIONS.md#experimental).

With `--verify --allow-llm`, Deprecify asks Claude to rewrite the function around each
finding that no recipe handles, such as a call to the retired Assistants API. Each fix is
then tested like a recipe, on top of the recipe changes already kept, and applied only
when nothing newly fails *and* passing tests ran it. Everything else is reported with the
reason, never applied.

- **Your key, your bill.** Sign in with `ant auth login`, or set `ANTHROPIC_API_KEY`, or
  save a key in this machine's keychain with `deprecify key set` (or the dashboard's
  Settings page). The request goes from your machine to Anthropic's API, never through
  Deprecify, and the key is never printed or written to a file.
- **Priced first.** Each fix is priced at its most before it is sent, from a free token
  count: "up to $0.41" for a typical function, which assumes the longest possible reply at
  the dearest rates. What it actually cost is recorded. Limits: $2 per run and $20 per
  month by default (`--max-cost`, `--monthly-cap`).
- **Narrow.** One function per file per run, Python only, and never a model retirement:
  which model to move to is your choice.
- **Nothing without it.** Scanning, checking, recipe fixes and verification all work with
  no key.

## `deprecify diff`: what changed between two spec versions

`deprecify diff old.yaml new.yaml` compares two OpenAPI 3.0 or 3.1 documents (JSON or
YAML files, or https URLs) operation by operation, from a client's side:

- **Requests break** when they stop accepting something they used to: a removed
  property, parameter or enum value, a newly required field, a narrower type, a
  removed `oneOf` variant, a body that is now required.
- **Responses break** when they stop providing something: a removed property or
  success status, a property that may now be missing or `null`.
- **Deprecations** are operations, parameters or properties newly marked
  `deprecated: true`. The removal date is read from an `x-sunset` extension, a
  declared `Sunset` header, or a sentence in the description ("scheduled the
  shutdown ... for November 30, 2026").
- **Safe** changes are additions and relaxations. Renaming a path parameter or
  spelling `enum: [x]` as `const: x` isn't a change.

Checked against real history ([`benchmarks/openapi_history.py`](../benchmarks/openapi_history.py)):
diffing commits of OpenAI's published spec reports the Evals API deprecation as 12
deprecated operations dated 30 November 2026 (the date on OpenAI's deprecations
page), the Local Shell removal as 33 requests that no longer accept it, a rewrite of
`enum` as `const` as no change, and the new Agents API as 49 safe additions.

### `deprecify diff --code`: which lines a spec change reaches

`deprecify diff old.json new.json --code .` scans the repository too, and lists the
places each breaking change or deprecation reaches. Given this `billing.py`:

```python
import stripe


def sign_up(email):
    return stripe.Customer.create(email=email, legacy_flag=True)


def guest():
    return stripe.Customer.create(description="guest")


def everyone(**filters):
    return stripe.Customer.list(**filters)
```

and a spec version that removes `legacy_flag`, makes `email` required and deprecates
listing customers, the end of the report reads:

```text
YOUR CODE: 3 changes reach 3 places in your code
  /home/you/shop
  POST /v1/customers
    ✖ request body: email: Now required.
        billing.py:9  doesn't send it
    ✖ request body: legacy_flag: Removed: requests that still send it may be rejected.
        billing.py:5  sends it
  GET /v1/customers
    △ operation: Marked deprecated.
        billing.py:13  calls it
  Linked 3 of 3 calls (stripe SDK and HTTP calls) to operations in the specs.
```

- **Raw HTTP calls** are matched by method and URL to a path template, after taking
  off the spec's server path (`https://api.openai.com/v1`).
- **SDK calls** are matched by name, which generated SDKs share with their paths:
  `client.chat.completions.create` is `POST /chat/completions`,
  `stripe.Customer.retrieve` is `GET /v1/customers/{customer}`, and
  `PaymentIntent.confirm` is `POST /v1/payment_intents/{intent}/confirm`. A call is
  linked only when exactly one operation fits. Whose SDK to look at comes from the
  spec's `servers`, or `--provider`.
- **Fields** are read from what the call writes out: keyword arguments, `json={...}`,
  object literals and `JSON.stringify({...})`. A removed field points at the calls
  that send it; a newly required one at those that don't. When part of a request is
  built elsewhere, the place is reported as "may send it" rather than skipped.

Checked on real code ([`benchmarks/spec_links.py`](../benchmarks/spec_links.py)): four
pinned repositories, in Python, JavaScript and Java, against pinned versions of
OpenAI's and Stripe's published specs. Each SDK method linked goes to the right
operation; webhook helpers and endpoints Stripe has since removed stay unlinked.

## Pull requests from CI (GitHub Action)

The same checks as in the dashboard, on every pull request and every morning:

```yaml
# .github/workflows/deprecify.yml
on:
  pull_request:
  schedule: [{cron: "17 6 * * *"}]    # and every morning: new problems become known every day
permissions: {contents: read, pull-requests: write, security-events: write}
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Deprecify-Labs/deprecify@v2.0.0   # a release tag: see the Releases page
        id: deprecify
        with: {audit: true, fail-on: high}
      - uses: actions/upload-artifact@v7
        with: {name: deprecify-report, path: "${{ steps.deprecify.outputs.report }}"}
```

- **On a pull request** it also reads the branch that the change goes into, and its one comment says
  what is new, what is fixed, and the score before and after. `fail-on` (`critical`, `high`,
  `medium` or `low`) counts only what is new, so old problems don't stop anybody's work.
- **On a schedule** everything counts, and new findings show up in code scanning.
- `outputs.report` is the whole dashboard as one HTML file, without code in it. `outputs.score` and
  `outputs.findings` are numbers for your own steps.

`uses: Deprecify-Labs/deprecify@<tag>` runs the Action from this repository at that release, and
installs Deprecify from the same checkout, so the Action and the tool are always the same version.
It is on the [GitHub Marketplace](https://github.com/marketplace/actions/deprecify) too.

### Only API shutdowns, and a pull request for each fix

Without `audit: true`, the Action checks API shutdowns alone, and it can open the pull requests that fix
them:

```yaml
# .github/workflows/shutdowns.yml
on:
  pull_request:
  schedule: [{cron: "23 6 * * 1"}]    # Mondays: open migration pull requests
permissions: {contents: write, pull-requests: write, security-events: write}
jobs:
  check:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Deprecify-Labs/deprecify@v2.0.0
        with: {fail-on: overdue}
  migrate:
    if: github.event_name == 'schedule'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Deprecify-Labs/deprecify@v2.0.0
        with: {mode: migrate}
```

- **`mode: check`** (default) uploads SARIF to code scanning, writes a job summary, and keeps one
  comment on the pull request up to date. `fail-on` (`overdue`, `soon`, `any`) fails the job.
- **`mode: migrate`** opens one pull request per recipe, on a `deprecify/<recipe>` branch, and
  updates it on the next run. The description comes from `deprecify migrate --format markdown`:
  what changed, the provider's notice, the test results before and after, and what to check by
  hand. With `verify: true` (the default) a change that breaks a test is left out. **It never
  merges anything.** Repositories must allow Actions to create pull requests (Settings → Actions).

The same description of a fix is available anywhere: `deprecify migrate --verify -f markdown -o pr.md`.

## Your AI assistant asks first (MCP)

Coding assistants learned APIs from old code, so they still write `openai.ChatCompletion.create`
and retired model IDs. `deprecify mcp` is an MCP server they can ask before they write:

| Tool | What it answers | Writes? |
|---|---|---|
| `is_retired` | Is this model ID, SDK call or endpoint deprecated or retired? When, what replaces it, and the provider's notice | No |
| `check_code` | What in this repository (or one file) is affected, and where | No |
| `audit_repository` | Everything that `deprecify audit` finds, or one kind of it, with the health score | No |
| `check_package` | Before a package is added or upgraded: does it exist, is it harmful, its known security problems, the version to move to, and its licence | No |
| `list_recipes` | Which migrations Deprecify can make | No |
| `plan_migration` | The diff a recipe would make, and what to check by hand | No |
| `apply_migration` | Make it. With `verify`, the project's tests run before and after in Docker, and only changes that broke no test are written | Yes |

AI assistants sometimes make up the name of a package, and somebody can register that name to put
something harmful in it. `check_package` says when a package doesn't exist.

It runs on your machine over stdio, with no account and no key. Nothing about your code is sent
anywhere: only the last two of the questions ask [the registries](#what-it-asks-the-registries), as
`deprecify audit` does. Set it up:

```bash
pipx install "deprecify[mcp]"
deprecify assistants                    # prints the setup for Claude Code, Codex, Cursor and Antigravity
deprecify assistants cursor --write     # or add it to this project: .cursor/mcp.json and a rule
```

`--write` adds the server to the client's project config (`.mcp.json`, `.codex/config.toml`,
`.cursor/mcp.json`, `.agents/mcp_config.json`), keeps what is already there, leaves a file it
can't parse alone, and adds one rule to `CLAUDE.md`, `AGENTS.md` or the client's rules folder:
ask `is_retired` before adding or changing a model ID or SDK call, and `check_package` before adding
a package. Running it twice changes nothing.
For Claude Code alone:

```bash
claude mcp add --scope project deprecify -- uvx --from "deprecify[mcp]" deprecify mcp
```

Tested with the MCP SDK's own client in the test suite, and in Claude Code (`claude mcp list`:
connected). Codex, Cursor and Antigravity read the same server; their setup follows each
client's documented format but hasn't been run in those clients yet.

## Can AI agents still integrate your API? (`deprecify agent-check`)

> **Experimental.** The Claude agent is tested with recorded runs, not yet against Anthropic's API, so its output and options may still change. See [LIMITATIONS.md](LIMITATIONS.md#experimental).

More and more integrations are written by AI coding agents. If your docs still show a
retired endpoint, or don't make a required field obvious, agents will keep writing code
that breaks. `agent-check` measures it:

```bash
deprecify agent-check openapi.json --docs docs/ --agent claude -f html -o agent-check.html
```

1. **Tasks.** One per operation in the spec (`--limit`, default 5), or your own in a TOML
   file (`--tasks`): a prompt and the operations a correct program calls.
2. **The agent** gets only your docs and the spec, through two tools (list the files, read
   one a page at a time), and submits one program per attempt (`--attempts`, default 3).
3. **Each program runs in Docker against a mock of your API**, built from the spec, with no
   network. The mock answers like your API, records every request, and returns 400 when a
   required parameter or body field is missing.
4. **The score**: an attempt works when it calls what the task expects, with nothing
   missing, and exits cleanly. The report lists the deprecated operations attempts still
   called, the deprecated SDK calls and retired model IDs in their code (from
   `deprecify check`), and the endpoints they invented.

Three recorded attempts at one task, run against OpenAI's published spec:

```text
1 of 3 attempts worked (33%) · cost $0.00

chat: 1 of 3 worked
  ✔ attempt 1
  ✖ attempt 2: never called POST /chat/completions; the program exited with 1
      deprecated in its code: Module-level API classes such as openai.ChatCompletion were removed in openai 1.0 (line 5, 6)
      deprecated in its code: GPT-4o, GPT-4o mini, GPT-4.1 and GPT-4.1 mini shut down on the OpenAI API (line 6)
  ✖ attempt 3: called POST /chat/completions, but it lacked body field 'messages'; the program exited with 1
```

- **Agents.** `--agent claude` uses your own Anthropic key (as for `--allow-llm`), with the
  same per-run and monthly limits; each turn's cost is estimated at its most before it is sent.
  `--agent recorded --recorded runs.json` replays attempts saved with `--record`, for free:
  to rerun the scoring after you change your docs' examples, or to compare agents.
- **Docker only.** The programs are written by an AI, so they never run on your machine.
- **Reports** in text, JSON and a self-contained HTML page to share.

## Migration kits for API providers

> **Experimental.** A prototype that fixes renames only, so its output and options may still change. See [LIMITATIONS.md](LIMITATIONS.md#experimental).

A provider that deprecates an endpoint can give its customers' Deprecify the knowledge to
find and fix it. A kit is one TOML file: knowledge-base entries in the usual format, plus
**renames** that fix the code.

```bash
deprecify kit init old-openapi.json new-openapi.json -p stripe \
  --source https://stripe.com/docs/upgrades -o kit.toml   # a first draft, to complete
deprecify kit check kit.toml                              # does it load?
deprecify check . --kit kit.toml                          # customers: what's affected
deprecify migrate . --kit kit.toml --verify               # customers: fix it, tested
deprecify kit action https://example.com/kit.toml -p Stripe -o deprecify-stripe.yml
```

- **`kit init`** compares two versions of the spec. Removed and newly deprecated operations
  become entries; an operation that kept its `operationId` but moved path becomes a URL
  rename. What a spec can't say, such as the SDK calls that reach an endpoint or what
  replaces a removal, is left as comments to fill in.
- **Renames** are `url = ["/v1/charges/{charge}/capture", "/v2/payments/{charge}/capture"]`
  (whatever the code puts where `{charge}` is moves along) or `call = ["old_name",
  "new_name"]`, in any language, only on lines the scan tied to one of the kit's entries.
  A flagged line no rename fits is left and listed to check by hand.
- **`kit action`** writes the workflow customers copy into `.github/workflows/`. It runs
  the Action with `kit:` set to where you publish the kit (https only), and opens a pull
  request with the fix, checked by their tests. It never merges anything.

This is a prototype: kits fix renames only, and a kit's entries match code like any other
entry, so `--kit` changes nothing for code that doesn't use your API.

## Command reference

| Command | What it does |
|---|---|
| `deprecify scan [PATH]` | Which API SDKs a repository uses, and where (default: current directory) |
| `deprecify check [PATH]` | Which deprecations affect it, how soon, what replaces them, and the source |
| `deprecify audit [PATH]` | Everything at once: a health score, shutdowns, known security problems, your own code, licences, and old and unused packages, with what fixes each |
| `deprecify notices [PATH]` | The names, licences and licence texts of the packages your app ships, as one file |
| `deprecify apis [NAME]` | The 108 supported providers: SDK packages, API hosts, changelog pages |
| `deprecify diff OLD NEW` | What changed between two versions of an OpenAPI spec (files or https URLs), for clients. With `--code PATH`, the places each change reaches |
| `deprecify migrate [PATH]` | Show the fixes the recipes would make, as a diff; `--apply` writes them |
| `deprecify ui [PATH]` | Open the dashboard in your browser, served from 127.0.0.1: a repository, or a report saved as JSON |
| `deprecify mcp` | Run the MCP server over stdio, for AI assistants. Needs the `mcp` extra |
| `deprecify assistants [CLIENT...]` | Print the MCP setup for Claude Code, Codex, Cursor and Antigravity; `--write` adds it to the project at `--path` |
| `deprecify agent-check SPEC` | Ask an AI agent to integrate the API from its docs, run the programs against a mock in Docker, and score them |
| `deprecify kit init\|check\|action` | Migration kits for API providers: draft one from two specs, check it, write the workflow for customers |
| `deprecify key set\|status\|forget` | Keep an Anthropic API key in this machine's keychain, for AI fixes. Never printed |
| `deprecify deprecations` | Every deprecation in the knowledge base, most urgent first |
| `deprecify --version` | Show the installed version |

| Option | Commands | What it does |
|---|---|---|
| `--format`, `-f` | all | `text` (default), `json`, `markdown`; `html` for `scan`, `check` and `audit`; `sarif` for `check` and `audit`; `migrate` takes `text`, `json` or `markdown` (a pull request's description) |
| `--json` | `scan`, `check`, `audit`, `diff`, `migrate` | Same as `--format json` |
| `--apply` | `migrate` | Write the changes: all of them or none. A file edited since the scan read it stops the write; a failed write puts back what it wrote |
| `--recipe`, `-r` | `migrate` | Run only this recipe. Repeatable. `--list` shows them all |
| `--verify` | `migrate` | Run the project's tests before and after, and label each change. Only changes that broke no test are shown and written |
| `--sandbox` | `migrate` | Where `--verify` runs the tests: `docker` (default), or `local`, on this machine, with network and no container |
| `--mock PROVIDER=SPEC` | `migrate` | During `--verify`, answer `openai` or `anthropic` requests from an OpenAPI spec. Repeatable |
| `--allow-llm` | `migrate` | With `--verify`: ask Claude to fix what no recipe covers, and keep a fix only when the tests pass and ran it |
| `--max-cost`, `--monthly-cap`, `--max-fixes` | `migrate` (the first two also `agent-check`) | Limits for AI fixes: dollars this run (default 2), dollars this month (default 20, or `DEPRECIFY_MONTHLY_CAP`), and how many fixes (default 5) |
| `--timeout` | `migrate`, `agent-check` | Seconds each install and test run may take (default 900) |
| `--output`, `-o FILE` | all | Write the report to a file instead of printing it. For `audit`: repeatable, and the file's ending says its format |
| `--since REPORT` | `audit` | Compare with a report saved as JSON: what is new, and what is gone. `--fail-on` then counts only what is new |
| `--with-code` | `audit` | In an HTML report: the lines around each place, with every key hidden |
| `--all` | `scan`, `check`, `audit` | Show every place instead of the first five |
| `--ecosystem`, `-e` | `scan`, `check`, `apis` | Only `python`, `js` or `java`. Repeatable |
| `--provider`, `-p` | `scan`, `check`, `deprecations` | Only this provider, such as `openai`. Repeatable |
| `--exclude`, `-x GLOB` | `scan`, `check`, `audit`, `notices`, `migrate`, `ui`, `diff --code` | Skip matching folders or files, such as `tests` or `*.spec.ts`. Repeatable |
| `--code PATH` | `diff` | Scan this repository and list the places each breaking change or deprecation reaches |
| `--provider`, `-p` | `diff` | Whose API the spec describes, such as `stripe`, when its `servers` don't say. Needed to link SDK calls |
| `--port` | `ui` | Port to listen on (default 8787, or the next free one) |
| `--host` | `ui` | Address to listen on (default `127.0.0.1`). Any other address needs `--password` |
| `--password` | `ui` | Password for the page, 12 characters or more. Prefer the `DEPRECIFY_UI_PASSWORD` variable |
| `--no-browser` | `ui` | Print the address instead of opening it |
| `--fail-on` | `check` | Exit with code 1 when anything is `overdue`, due within 90 days (`soon`), or at all (`any`) |
| `--fail-on` | `diff` | Exit with code 1 on `breaking` changes, or on `deprecation`s too. With `--code`, only changes that reach your code count |
| `--fail-on` | `audit` | Exit with code 1 when a problem is this serious or worse: `critical`, `high`, `medium` or `low` |
| `--offline` | `audit`, `notices` | Download nothing and ask no registry. What is kept from before is used |
| `--as-of DATE` | `check` | Judge deadlines on another day, such as your next release date |
| `--kb PATH` | `check`, `audit`, `deprecations` | Add your own knowledge-base TOML file or folder |
| `--kit PATH` | `check`, `audit`, `migrate` | Add a provider's migration kit: its deprecations, and for `migrate` the `provider-kit` recipe |
| `--docs`, `--tasks`, `--limit` | `agent-check` | The API's docs folder; your own tasks (TOML), or how many to derive from the spec (default 5) |
| `--agent`, `--recorded`, `--record` | `agent-check` | `claude` (your key) or `recorded` (replay a saved file); save attempts to replay later |
| `--attempts` | `agent-check` | Attempts per task (default 3) |
| `--category`, `-c` | `apis` | Only categories containing this text, such as `payments` |

| Exit code | Meaning |
|---|---|
| `0` | Completed (unreadable files are listed, not fatal) |
| `1` | `check --fail-on`, `audit --fail-on` or `diff --fail-on` matched at least one finding, or `migrate --verify` found a recipe that breaks tests |
| `2` | Bad input: the path is not a directory, an option is invalid, or a knowledge-base file is malformed |

### JSON output

```json
{
  "root": "/home/you/acme",
  "files_scanned": 3,
  "languages": { "Java": 1, "Python": 1, "TypeScript": 1 },
  "apis": [
    {
      "provider": "openai",
      "package": "openai",
      "ecosystem": "pypi",
      "declared": { "name": "openai", "specifier": ">=1.0", "source": "requirements.txt", "locked": false, "ecosystem": "pypi" },
      "locked": { "name": "openai", "specifier": "==1.54.0", "source": "uv.lock", "locked": true, "ecosystem": "pypi" },
      "call_sites": [
        { "file": "api/chat.py", "line": 1, "symbol": "from openai import OpenAI", "kind": "import" },
        { "file": "api/chat.py", "line": 5, "symbol": "openai.OpenAI", "kind": "call" },
        { "file": "api/chat.py", "line": 8, "symbol": "openai.OpenAI().chat.completions.create", "kind": "call" }
      ]
    }
  ],
  "errors": []
}
```

(The other three APIs are left out above.) `declared` is `null` when an SDK is
used but not listed in any manifest. That's often a sign of an unpinned,
transitive dependency. `locked` is `null` when no lockfile pins it. Locked
specifiers are always written `==version`, in every ecosystem.

## What 2.0 promises

Deprecify follows [Semantic Versioning](https://semver.org/). Until 3.0, these won't change in a way that
breaks a script or a workflow:

- **Commands and options:** every command and option in the [command reference](#command-reference),
  and what each one means. New ones may be added.
- **Exit codes:** `0`, `1` and `2`, as in the table above.
- **JSON and SARIF:** the fields of `--format json` for `scan`, `check`, `audit`, `diff` and `migrate`,
  and the SARIF that `check` and `audit` write. Fields may be added, never renamed or removed. The names
  of problems, such as `security:pypi:jinja2`, stay the same from scan to scan.
- **The GitHub Action:** its inputs and outputs.
- **Files you write:** `deprecify.toml`, and the TOML that `--kb` reads.
- **Python:** 3.12 stays supported until its end of life, in October 2028.

Not promised, because they're for people rather than scripts, or still new:

- The wording and layout of `text`, `markdown` and `html` output, and of the dashboard.
- The deprecation data, the security list and the health score: new problems become known, so the same
  code can get another score tomorrow.
- The [experimental features](LIMITATIONS.md#experimental): AI fixes (`--allow-llm`),
  `agent-check --agent claude`, migration kits (`kit`, `--kit`), `--mock`, and the MCP server's
  tools.

Fixes and new data come in patch releases (2.0.1), new features in minor ones (2.1.0).

### Coming from version 1

Nothing has to change: every command, option, workflow and file of version 1 works in version 2. Two
things look different. `deprecify ui` is a new dashboard, and every install has it, so `deprecify[ui]` still
installs but adds nothing.

## Supported APIs

**108 API providers, 241 SDK packages**, in Python (PyPI), JavaScript/TypeScript
(npm) and Java (Maven and Gradle). "Raw HTTP" means calls made without the SDK
are found too, for the 74 providers whose API host is known: `requests`, `httpx`,
`aiohttp` or `urllib` in Python; `fetch`, `axios`, `got`, `ky` or `new URL()` in
JavaScript; `URI.create`, `HttpRequest`, `RestTemplate`, `WebClient`, OkHttp or
Apache `HttpGet`/`HttpPost` in Java.

| Category | Providers |
|---|---|
| AI models (15) | Anthropic, OpenAI, Google Gemini API, Google Generative AI SDK (legacy), Google Vertex AI, Azure OpenAI, Mistral AI, Cohere, Groq, xAI, DeepSeek, Together AI, Fireworks AI, Perplexity, OpenRouter |
| AI speech, images and embeddings (7) | Hugging Face, Replicate, Stability AI, Voyage AI, ElevenLabs, AssemblyAI, Deepgram |
| AI frameworks and vector databases (14) | LangChain (core, community, OpenAI), LangChain4j, LlamaIndex, LiteLLM, Spring AI, Semantic Kernel, Vercel AI SDK, Pinecone, Weaviate, Qdrant, Chroma |
| Payments and commerce (14) | Stripe, Plaid, PayPal (and its legacy REST and Checkout SDKs), Shopify, Braintree, Adyen, Square, Razorpay, GoCardless, Mollie, Paddle, Checkout.com |
| Messaging and email (12) | Twilio, Twilio SendGrid, Resend, Slack, Vonage, Mailgun, Postmark, Mailchimp, Discord, Telegram Bot API, Pusher, OneSignal |
| Developer platforms (6) | GitHub, GitLab, Atlassian (Jira, Confluence), Linear, Datadog, PagerDuty |
| CRM, productivity and documents (11) | HubSpot, Salesforce, Notion, Airtable, Asana, Intercom, Zendesk, Docusign, Dropbox, Xero, Contentful |
| Identity, analytics, maps and social (12) | Auth0, Okta, Clerk, Mixpanel, Segment, Google Maps Platform, Mapbox, Google Ads API, Google APIs, Meta Graph API, X (Twitter), Reddit |
| Cloud (17) | AWS (and the end-of-support JavaScript v2 and Java 1.x SDKs), Google Cloud Storage, BigQuery, Pub/Sub, Firestore, Firebase Admin, Azure Blob Storage, Cosmos DB, Service Bus, Key Vault, Cloudflare, Supabase, Vercel, DigitalOcean, Heroku |

`deprecify apis` lists each provider's packages, API hosts and the page where it
announces deprecations (45 providers have one recorded); `--format json` gives
all of it. Adding an API is a two-line change in its category file in
[`src/deprecify/known_apis/`](../src/deprecify/known_apis). See
[CONTRIBUTING.md](../CONTRIBUTING.md), or
[request one](https://github.com/Deprecify-Labs/deprecify/issues/new?template=api_request.yml).

## What `deprecify check` knows

153 entries from 19 providers, each checked by hand against the provider's own deprecation
page, changelog or migration guide. A daily job reads those pages and proposes changes for a
person to review. `deprecify deprecations` lists them all, and `check` says how old its data is.

| Provider | Entries | Covers |
|---|---|---|
| OpenAI | 40 | 146 retired or retiring model IDs (GPT-3 to GPT-5, o-series, realtime, audio, image, Sora); the Assistants API; the Realtime beta; Edits, Fine-tunes, Engines, Prompts, Evals and audio translations endpoints; self-serve fine-tuning; the Python 1.0 and Node 4 SDK removals |
| Google | 36 | 58 Gemini API model IDs; the end of support for `google-generativeai` and `@google/generative-ai`; the Vertex AI SDK's generative modules (removed after 24 June 2026) |
| Groq | 24 | 39 model IDs |
| Mistral AI | 20 | 51 model IDs |
| Anthropic | 11 | 23 Claude model IDs |
| Cohere | 5 | 13 model IDs; the deprecated Generate, Summarize, Classify and Connectors endpoints |
| HubSpot | 3 | OAuth v1 (shuts down 16 February 2027), Contact Lists v1, HubDB v2 |
| PayPal | 3 | The legacy Python and Node.js REST SDKs and the Checkout Node.js SDK |
| AWS | 2 | End of support for the SDK for JavaScript v2 and the SDK for Java 1.x |
| Hugging Face | 2 | `huggingface_hub` 1.0 removals (`Repository`, Keras 2 and TensorFlow helpers); `InferenceApi` |
| LangChain | 2 | LangChain 1.0 moving chains, retrievers, the hub and older modules to `langchain-classic`, in Python and JavaScript |
| Pinecone | 2 | `pinecone.init()` (Python SDK v3) and the legacy `PineconeClient` (Node.js) |
| LangChain4j | 1 | `ChatLanguageModel` renamed to `ChatModel` in 1.0 |
| Slack | 1 | `files.upload` (sunset 12 November 2025) |
| Stripe | 1 | The Sources API |

Your own deprecations, such as an internal API's sunset or a provider notice not
covered yet, go in a TOML file passed with `--kb`. API providers can ship theirs, with
the fixes, as a [migration kit](#migration-kits-for-api-providers) (`--kit`).

## Accuracy

Every check was tried on public code, and what it found was read by hand:

| Check | Right |
|---|---|
| Uses of an API that the scanner finds, on 57 projects (23,800 files) | **337 of 340 (99.1%)** |
| API shutdowns that reach the code | 39 of 40 |
| Database queries built from what a user sends | 210 of 212 |
| Certificate checks that are off | 231 of 241 |
| Workflows that run text from anybody | 11 of 11 |
| Unused packages | 76 of 76 |
| Known security problems, against OSV.dev's own answers | 5,459 of 5,460 packages |

The scanner finds every file that imports an SDK, if the file can be read, and an estimated 93% (Python) to
97% (JavaScript, TypeScript and Java) of the uses in them. What it passes over is in the
[limitations](LIMITATIONS.md).

On the same 57 projects, `deprecify check` found **570 shutdowns in 33 of them**, at 13,992 places (as of 25
December 2026). How each number was measured, every row that was read, and how to run it again:
**[benchmarks/RESULTS.md](../benchmarks/RESULTS.md)**.
