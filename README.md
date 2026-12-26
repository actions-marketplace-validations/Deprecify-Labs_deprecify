<p align="center">
  <a href="https://deprecify.pages.dev"><img src="docs/brand/png/deprecify-logo.png" alt="Deprecify" height="64"></a>
</p>

<p align="center">
  <a href="https://github.com/Deprecify-Labs/deprecify/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Deprecify-Labs/deprecify/ci.yml?branch=main&label=CI" alt="CI"></a>
  <a href="https://codecov.io/gh/Deprecify-Labs/deprecify"><img src="https://img.shields.io/codecov/c/github/Deprecify-Labs/deprecify" alt="Coverage"></a>
  <a href="https://pypi.org/project/deprecify/"><img src="https://img.shields.io/pypi/v/deprecify" alt="PyPI"></a>
  <a href="https://pypi.org/project/deprecify/"><img src="https://img.shields.io/pypi/pyversions/deprecify" alt="Python versions"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue" alt="License: Apache 2.0"></a>
  <a href="https://deprecify.pages.dev"><img src="https://img.shields.io/badge/Website-deprecify.pages.dev-2b59ff" alt="Website"></a>
</p>

<p align="center">
  <b>Know what will break your app, and fix it first.</b>
  <br/>
  Deprecify 2 checks your code for API shutdowns, unsafe packages, licence conflicts and risky lines.
  It runs on your own computer, and shows you every fix before anything changes.
</p>

<p align="center">
  <a href="#get-started-in-30-seconds"><b>Get started</b></a> &nbsp;&middot;&nbsp;
  <a href="#whats-new-in-version-2">What's new in version 2</a> &nbsp;&middot;&nbsp;
  <a href="https://deprecify.pages.dev/try">Try it in your browser</a> &nbsp;&middot;&nbsp;
  <a href="docs/GUIDE.md">Guide</a> &nbsp;&middot;&nbsp;
  <a href="docs/LIMITATIONS.md">Limitations</a> &nbsp;&middot;&nbsp;
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img src="docs/images/readme-hero.jpg" alt="Deprecify, version 2: know what will break your app, and fix it first. The dashboard at sunset, with a health score of 50 out of 100" width="900">
</p>

---

## Why Deprecify

On 14 January 2027, OpenAI switches off GPT-4o, and every app that still asks for it gets an error.
Shutdowns like that have a date, but nobody tells you which of your lines they reach. The same is
true for the other things that go wrong quietly: a package with a new security problem, a licence
that asks for your source code, a key that somebody left in a file.

Deprecify finds them in your repository, puts the most urgent first, and helps you fix each one.

- **It runs on your computer.** Your code is read, never run and never uploaded. There is no account
  and no tracking.
- **Every problem says why.** Which lines, when it hurts, what fixes it, and a link to the page that
  says so.
- **You see every fix first.** It is made on a copy, tested with your own tests, and shown line by
  line. Then you decide.

---

## What's new in version 2

Version 1 told you which API shutdowns reach your code. Version 2 checks everything your app is
built on, shows it in one dashboard on your own computer, and helps you fix it.

| New | What you get |
|---|---|
| **One dashboard** | A health score out of 100, every problem in one list, and a page for each question you may have. It comes with every install |
| **Security problems** | In the packages you install, checked against a public list that is new every day |
| **Your own code** | Secret keys, unsafe database queries, switched-off certificate checks, and GitHub workflows that strangers can use |
| **Licences** | What each one lets you do, what it asks for, and which ones don't fit the way your app is used |
| **Old and unused packages** | And which of your lines an upgrade breaks, before you make it |
| **Fix it** | The change is made on a copy, tested with your tests, shown in red and green, and saved to a new branch |
| **Fix plan and history** | What to do first, the score after each step, and what changed since the last scan |
| **Pull requests and AI assistants** | The same checks in the GitHub Action, and for Claude Code, Codex, Cursor and Antigravity |

**Coming from version 1?** Run `pipx upgrade deprecify`, or `uv tool upgrade deprecify`. Every command,
option and workflow from version 1 [works as before](docs/GUIDE.md#coming-from-version-1). All the changes
are in the [changelog](CHANGELOG.md#200).

---

## Get started in 30 seconds

You need Python 3.12 or newer, and pipx or uv:

```bash
pipx install deprecify        # or: uv tool install deprecify
```

Then, in your project's folder:

```bash
deprecify ui
```

That opens the dashboard in your browser. Nothing to set up. [Try it on an example
first](https://deprecify.pages.dev/try), without installing anything.

**No pipx?** It doesn't come with Python. Install it once, then open a new terminal:

| System | Command |
|---|---|
| macOS | `brew install pipx && pipx ensurepath` |
| Ubuntu, Debian | `sudo apt install pipx && pipx ensurepath` |
| Windows | `py -m pip install --user pipx && py -m pipx ensurepath` |

Or skip installing with [uv](https://docs.astral.sh/uv/getting-started/installation/), which
also fetches Python 3.12+ if you don't have it: `uvx deprecify check .`

Plain `pip install deprecify` usually fails outside a virtual environment: Homebrew, Debian and
Ubuntu stop it with `externally-managed-environment`, and macOS's own Python is too old.

**Three languages, every system.** Python, JavaScript/TypeScript and Java, on macOS, Linux and
Windows. For AI fixes or your AI assistant, name the extras: `pipx install "deprecify[ai,mcp]"`.

---

## What it finds

| | What you see |
|---|---|
| **API shutdowns** | Calls, endpoints and AI models that have stopped, or have a date when they will. 153 announced changes from 19 providers, 330 model IDs |
| **Unsafe packages** | Known security problems in what you install, checked against a public list that is new every day. Harmful packages come first |
| **Risky code** | Secret keys in files, database queries built from what a user sends, certificate checks that are off, GitHub workflows that strangers can use |
| **Old packages** | How far behind you are, versions of Python, Node.js and Java without security updates, and which of your lines an upgrade breaks |
| **Licence conflicts** | What each licence lets you do and asks for, for the way your app is used, with your own rules |
| **Unused packages** | Installed, but your code never uses them, so you can take them out |

<p align="center">
  <img src="website/public/shots/shutdown.webp" alt="The Problems page: a list with the most urgent first, and beside it one problem, GPT-4o shutting down, with the lines that use it, the replacement and a Fix it button" width="900">
  <br/><em>One list, the most urgent first. Each problem shows the lines, the deadline and the fix.</em>
</p>

---

## Fix it

Click **Fix it**. Deprecify changes a copy of your last commit, updates the lockfile, runs your tests
before and after, and shows every changed file: removed lines in red, added lines in green.

<p align="center">
  <img src="website/public/shots/fix.webp" alt="The Fix it page for openai 0.x to 1.x: five changed files in red and green, and the project's 11 tests passing before and after" width="900">
  <br/><em>A real fix of the example project: five files, and its own 11 tests pass before and after.</em>
</p>

- **Your files stay as they are** until you click **Save to a new branch**. Your open branch and
  unsaved work aren't touched.
- **You open the pull request.** Copy the command, the title and the description. Deprecify never
  merges, and never needs your GitHub account.
- **It is honest about tests.** Without Docker, or when no test ran the changed lines, it says *not
  tested* or *needs review*, never *safe*.

The same fixes work in the terminal, for API shutdowns:

```bash
deprecify migrate . --verify            # show the change, checked by your tests
deprecify migrate . --verify --apply    # and write it
```

| Label | Meaning |
|---|---|
| ✔ **verified** | Nothing newly fails, and passing tests ran the changed code |
| ? **needs review** | Nothing newly fails, but no test ran some of the change |
| ✖ **breaks tests** | A test that passed before fails with it: not shown, not written |

Eight recipes, each tested on a small repository before and after: OpenAI 0.x to 1.x (Python),
OpenAI v3 to the current client (Node), retired model IDs in any language, LangChain 1.0
imports, Pinecone v3, Slack's file upload, Hugging Face's repo settings, and the AWS SDK for
Java 1.x to 2.x for S3. On a real project, [scrapeghost](https://github.com/jamesturk/scrapeghost)
at its last openai 0.x commit, `migrate` moved it to openai 1.x with no edits by hand, and all
37 of its own tests passed before and after.

---

## The dashboard, page by page

`deprecify ui` opens it in your browser. It answers only to your computer.

<table>
  <tr>
    <td width="50%" valign="top"><img src="website/public/shots/packages.webp" alt="The Packages page as a ring chart: the app in the middle, the packages it chose and what they bring in, coloured by health"><br/><b>Packages.</b> Your app in the middle, the packages you chose, and what they bring in. Click one to go deeper.</td>
    <td width="50%" valign="top"><img src="website/public/shots/graph.webp" alt="The graph of one package, requests: what needs it on the left, and what it needs on the right"><br/><b>Graph.</b> What needs a package, and what it needs. The red ones have a known security problem.</td>
  </tr>
  <tr>
    <td valign="top"><img src="website/public/shots/map.webp" alt="The code map: every file as a box, bigger for more code, coloured by its worst problem"><br/><b>Code map.</b> Every file as a box. Bigger means more code, and the colour is its worst problem.</td>
    <td valign="top"><img src="website/public/shots/licences.webp" alt="The Licences page: what each licence allows and asks for, and how many packages have it"><br/><b>Licences.</b> Say who uses your app, and see what each licence allows, asks for, or doesn't fit.</td>
  </tr>
  <tr>
    <td valign="top"><img src="website/public/shots/plan.webp" alt="The Fix plan: first what is failing, then the quick fixes, with the score after each step"><br/><b>Fix plan.</b> What to do first, what is ready to fix, and your score after each step.</td>
    <td valign="top"><img src="website/public/shots/history.webp" alt="The History page: the score over a year, and what changed it"><br/><b>History.</b> How the score moved, and why: what is new, what is gone, and what got worse.</td>
  </tr>
  <tr>
    <td valign="top"><img src="website/public/shots/code.webp" alt="A problem in the project's own code: a database query built from what a user sends, with the line and how to write it"><br/><b>Problems.</b> The line itself, why it matters, and how to write it instead.</td>
    <td valign="top"><img src="website/public/shots/night.webp" alt="The Overview at night: the same page in dark blue"><br/><b>Overview, at night.</b> Light, night, or the same as your computer.</td>
  </tr>
</table>

One score out of 100 says how healthy the project is, and
[how it is counted](docs/GUIDE.md#the-health-score) is written down. **Share** makes the whole
dashboard into one HTML file that opens anywhere, without your code in it unless you choose that.

### See it on real projects

<p align="center">
  <a href="https://deprecify.pages.dev/explore"><img src="website/public/shots/explore.webp" alt="The Explore page of the website: twelve open-source projects with their scores, problems and next deadlines" width="900"></a>
  <br/><em>Twelve open-source AI projects, checked every week. Each opens in the same dashboard.</em>
</p>

[Explore them](https://deprecify.pages.dev/explore), or [try the example](https://deprecify.pages.dev/try)
that is in these pictures. Nothing to install.

---

## In the terminal

`deprecify audit` finds everything the dashboard finds. This is the example project (a real run, on
25 December 2026, shortened):

```text
Read 16 files (14 Python, 2 TypeScript) in /home/you/support-bot

Health score: 50 of 100.

CRITICAL (5)
  …
  ✖ GPT-4o, GPT-4o mini, GPT-4.1 and GPT-4.1 mini shut down on the OpenAI API
    shutdown · OpenAI · 20 days left
    After 14 January 2027, these calls stop working.
    3 lines use it. That works until the day it goes.
    Use instead: gpt-6-luna.
    Source: https://developers.openai.com/api/docs/deprecations
      config.yaml:2  gpt-4o
      config.yaml:5  gpt-4o-mini
      support_bot/answers.py:22  gpt-4o
  ✖ Stripe key written in the code
    your code · support_bot/refunds.py · Change the key
    Anyone who can read this code can use the key. It stays in Git's history, also after somebody takes it out.
    Make a new key and switch this one off. Then keep the new one outside the code, such as in an environment variable.
      support_bot/refunds.py:5  sk_live_…
  …
```

| Command | What it does |
|---|---|
| `deprecify ui` | The dashboard |
| `deprecify audit .` | Everything at once, as text, JSON, HTML, Markdown or SARIF. `--fail-on high` stops a build |
| `deprecify check .` | Only API shutdowns, offline: which reach your code, how soon, and what replaces them |
| `deprecify scan .` | Which APIs the code uses, with versions, and where |
| `deprecify migrate . --verify --apply` | Fix what the recipes cover, and keep what your tests pass |
| `deprecify notices .` | The file of licences and copyrights to ship with your app |
| `deprecify diff OLD NEW --code .` | What changed between two OpenAPI specs, and where it reaches your code |

Every option, output format and exit code: [the command reference](docs/GUIDE.md#command-reference).

---

## On every pull request

```yaml
# .github/workflows/deprecify.yml
on:
  pull_request:
  schedule: [{cron: "17 6 * * *"}] # every morning too: security problems become known every day
permissions: {contents: read, pull-requests: write, security-events: write}
jobs:
  deprecify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Deprecify-Labs/deprecify@v2.0.0
        with: {audit: true, fail-on: high}
```

One comment says what is new, what is fixed and how the score moves. `fail-on` counts only what the
pull request adds, so old problems stop nobody's work. Without `audit: true`, the Action checks API
shutdowns alone. With `mode: migrate`, it opens one pull request for each fix.
**It never merges anything.** More: [the guide](docs/GUIDE.md#pull-requests-from-ci-github-action).

Any other CI: `deprecify audit . --fail-on high`, or `deprecify check . --fail-on soon`.

---

## With AI coding assistants

Assistants learned APIs from old code, so they still write `openai.ChatCompletion.create` and
retired model IDs. Deprecify is a tool they can ask first. It runs on your computer, with no account
and no key.

```bash
pipx install --force "deprecify[mcp]"
deprecify assistants                   # the setup for Claude Code, Codex, Cursor and Antigravity
deprecify assistants cursor --write    # or add it to this project, with a rule to ask first
```

| Tool | What it answers | Writes? |
|---|---|---|
| `is_retired` | Is this model ID, SDK call or endpoint deprecated? When, what replaces it, and the notice | No |
| `check_code` | What in this repository, or one file, is affected, and where | No |
| `audit_repository` | Everything that `deprecify audit` finds, with the health score | No |
| `check_package` | Before a package is added: does it exist, is it harmful, its security problems and its licence | No |
| `list_recipes` | Which migrations Deprecify can make | No |
| `plan_migration` | The diff a recipe would make, and what to check by hand | No |
| `apply_migration` | Make it; with `verify`, only changes that broke no test are written | Yes |

---

## How it works

<p align="center">
  <img src="docs/images/how-it-works.png" alt="How Deprecify works: your code, your packages and public data are read on your computer, in five steps (read, check, fix, test, save), and the results appear in the dashboard, the terminal, the GitHub Action and AI assistants" width="900">
</p>

1. **Read.** Each file becomes a syntax tree (Python's own `ast`, tree-sitter for JavaScript,
   TypeScript and Java), and every name is followed to the SDK it stands for. A name it can't
   resolve is skipped, never guessed. Versions come from 16 manifest and lockfile formats.
2. **Check.** What was found is compared with public data on your computer: the
   [deprecation data](src/deprecify/deprecations/data) that ships with Deprecify, a security list
   made every night from [OSV.dev](https://osv.dev), and what the package registries say about
   versions and licences.
3. **Fix.** Recipes rewrite code through [LibCST](https://github.com/Instagram/LibCST) and
   tree-sitter, so formatting and comments stay. For a package, the manifest and lockfile are
   updated by your own package manager.
4. **Test.** Two copies without secrets files run your tests in Docker, one before and one after the
   change, with no network, a read-only system and no admin rights.
5. **Save.** One commit on a new branch, only when you ask.

| Rule | In practice |
|---|---|
| **Read, never run** | Your code and your packages are read as text. Only your tests run, in a container |
| **Skip rather than guess** | A false alarm costs more trust than a miss, so unresolved names are left out |
| **95 of 100, or it doesn't ship** | Every new check was read by hand on public code before it was added |
| **"Unknown" is an answer** | It says when it can't tell, and never calls your code safe |
| **A person merges** | It never pushes to a default branch and never merges |
| **Every deprecation cites a source** | No entry loads without a link to the provider's own notice |

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## What it knows

153 deprecations from 19 providers, each checked by hand against the provider's own page. A daily
job reads those pages and proposes changes for a person to review, and `deprecify check` says
how old its data is.

| Provider | Entries | Covers |
|---|---|---|
| OpenAI | 40 | 146 retired or retiring model IDs; the Assistants API; Edits, Fine-tunes, Engines and other endpoints; the Python 1.0 and Node 4 SDK removals |
| Google | 36 | 58 Gemini model IDs; end of support for `google-generativeai` and `@google/generative-ai`; the Vertex AI SDK's generative modules |
| Groq · Mistral AI · Anthropic · Cohere | 60 | 126 model IDs; Cohere's Generate, Summarize and Classify endpoints |
| HubSpot · PayPal · AWS · Hugging Face · LangChain · Pinecone · LangChain4j · Slack · Stripe | 17 | OAuth v1, retired SDKs, the AWS SDK for JavaScript v2 and Java 1.x, LangChain 1.0, `pinecone.init()`, `files.upload`, the Sources API, and more |

Run `deprecify deprecations` for all of them. Your own, such as an internal API's sunset, go in a
TOML file passed with `--kb`. The full table, and the 108 providers `scan` recognises, are in
[the guide](docs/GUIDE.md#what-deprecify-check-knows).

---

## Accuracy

| What was checked by hand, on public code | Right |
|---|---|
| Uses of an API found by the scanner, on 57 repositories (23,800 files) | **337 of 340 (99.1%)** |
| Database queries built from what a user sends | 210 of 212 |
| Certificate checks that are off | 231 of 241 |
| Unused packages, on 30 repositories | 76 of 76 |
| Known security problems, against OSV.dev's own answers | 5,459 of 5,460 packages |

The wrong ones led to fixes, so today's numbers are a little better. Method, every reviewed row and
how to run it again: **[benchmarks/RESULTS.md](benchmarks/RESULTS.md)**.

---

## Privacy

| | What uses the internet, and what is sent |
|---|---|
| `scan`, `check`, `migrate` | Nothing. They work offline |
| `audit` and the dashboard | One download a day of the security list, the same for everybody. And PyPI, npm and Maven Central are asked about your packages by name, as your package manager does. Private packages are skipped. `--offline` or Settings turns each off |
| Your tests, for a fix | Packages are installed with internet, then the tests run with none. Your secrets files stay out |
| AI fixes, off by default | The function being fixed goes to Anthropic with your own key. Each fix is priced before it is sent, and stops at a limit you set |

The dashboard answers only on `127.0.0.1`, with a new key each time it starts, and loads nothing from
the web. A secret key found in your code is never shown in full, saved in a report, or sent. No
telemetry, anywhere. The details: [SECURITY.md](SECURITY.md).

---

## For API providers

- **`deprecify agent-check`** asks an AI agent to integrate your API from your docs, runs what it
  writes against a mock of the API in Docker, and scores it: which attempts worked, which still
  called deprecated endpoints, and which invented ones.
- **Migration kits** (a prototype) package your deprecations with the renames that fix them, so
  your customers' `deprecify migrate --kit` opens the fix as a pull request.

Both are in [the guide](docs/GUIDE.md#can-ai-agents-still-integrate-your-api-deprecify-agent-check).

---

## Learn more

- **[The guide](docs/GUIDE.md)**: the dashboard, every command, licences, the Action, assistants,
  and the full lists.
- **[Known limitations](docs/LIMITATIONS.md)**: what it misses, so you know when to look for yourself.
- **[The website](https://deprecify.pages.dev)**: the example dashboard, and what stops next.
- **[Explore](https://deprecify.pages.dev/explore)**: the dashboard on twelve open-source AI projects,
  such as AutoGPT, mem0 and LLM, with every place linked to its line on GitHub.

---

## Contributing

The most useful contribution is telling us **which API change broke your code**:
[request an API or a deprecation](https://github.com/Deprecify-Labs/deprecify/issues/new?template=api_request.yml)
with a link to the provider's notice. To work on the code, see [CONTRIBUTING.md](CONTRIBUTING.md);
everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). Report security problems privately:
[SECURITY.md](SECURITY.md). If something is hard to use with a keyboard or a screen reader, see
[ACCESSIBILITY.md](ACCESSIBILITY.md).

## License

Apache 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 Deprecify Labs.

<p align="center">
  Made by <a href="https://github.com/Deprecify-Labs">Deprecify Labs</a>.
</p>
