# How Deprecify works

For contributors: the design of version 2, the code, and how it is built and tested. To use Deprecify, read
[the guide](GUIDE.md); what it can't do yet is in [LIMITATIONS.md](LIMITATIONS.md).

## The design

```mermaid
flowchart LR
    subgraph IN["What it reads"]
        CODE["<b>Your code</b><br/><small>Python, JavaScript, TypeScript,<br/>Java, and settings files</small>"]
        PACK["<b>Your packages</b><br/><small>16 manifest and lockfile formats</small>"]
        DATA[("<b>Public data</b><br/><small>deprecations, the security list,<br/>the package registries</small>")]
    end

    subgraph CORE["On your computer"]
        SCAN["<b>Scanner</b><br/><small>which line uses which API</small>"]
        CHECKS["<b>Six checks</b><br/><small>shutdowns, security, your code,<br/>old packages, licences, unused packages</small>"]
        AUDIT["<b>Audit</b><br/><small>one list of problems, one score</small>"]
        FIX["<b>Fix it</b><br/><small>on a copy of the last commit</small>"]
        TEST["<b>Your tests</b><br/><small>in Docker, with no internet</small>"]
    end

    subgraph OUT["Where you see it"]
        UI["<b>Dashboard</b><br/><small>on 127.0.0.1</small>"]
        CLI["<b>Terminal</b><br/><small>text, JSON, HTML, Markdown, SARIF</small>"]
        GHA["<b>GitHub Action</b><br/><small>what is new in a pull request</small>"]
        MCP["<b>AI assistants</b><br/><small>they ask before they write</small>"]
        BRANCH["<b>A new branch</b><br/><small>you open the pull request</small>"]
    end

    CODE --> SCAN
    SCAN --> CHECKS
    PACK --> CHECKS
    DATA --> CHECKS
    CHECKS --> AUDIT
    AUDIT --> UI
    AUDIT --> CLI
    AUDIT --> GHA
    AUDIT --> MCP
    AUDIT --> FIX
    FIX --> TEST
    TEST --> BRANCH

    classDef box fill:#ffffff,stroke:#7884aa,color:#101a3a
    classDef main fill:#e9eeff,stroke:#2b59ff,stroke-width:2px,color:#101a3a
    classDef out fill:#fff1e2,stroke:#df6710,color:#101a3a
    class CODE,PACK,DATA box
    class SCAN,CHECKS,AUDIT,FIX,TEST main
    class UI,CLI,GHA,MCP,BRANCH out
```

Everything starts with the scanner, which finds the lines that use an API. The other checks look at your
packages and at your own code, and all of them end in one list of problems with one score. The dashboard, the
terminal, the Action and the assistants show that same list.

The public data comes from three places. The deprecations ship with Deprecify: each is checked by hand against
the provider's own page, and a daily job reads 45 of those pages and proposes changes for a person to review.
The security list is made every night from OSV.dev. The registries are asked about your packages, by name.

### From a problem to a fix

1. **Read.** Your code becomes a syntax tree, and your lockfiles one list of packages. Nothing is run.
2. **Check.** What was found is compared with the public data, on your computer.
3. **Fix.** A recipe rewrites the code, or a package moves to another version, on a copy of your last commit.
4. **Test.** Your own tests run on both copies, before and after the change.
5. **Save.** One commit on a new branch, when you ask for it. You open the pull request.

Without a fix, a problem still says which lines, by when, and the page that says so.

### Design principles

| Principle | What it means in practice |
|---|---|
| **Read, never run** | The scanner reads source as a syntax tree. It never imports or runs your code. Only your tests run, in a container |
| **Skip rather than guess** | A name that the scanner can't resolve is left out, not inferred. A false alarm costs more trust than a miss |
| **95 of 100, or it doesn't ship** | A new check is read by hand on public code before it is added: [the numbers](../benchmarks/RESULTS.md) |
| **"Unknown" is an answer** | It says when it can't tell whether an upgrade breaks something, and never that a change is safe |
| **Recipes first, AI last** | Known changes are code transforms with tests of their own. AI is off, and only for what no recipe covers |
| **A person merges** | Deprecify makes a branch or a pull request. It never pushes to a default branch and never merges |
| **Every deprecation has a source** | An entry without a link to the provider's own notice doesn't load |
| **Your code stays with you** | `scan`, `check` and `migrate` use no network; with `--verify`, a container installs your packages. `audit` and the dashboard download one list a day, the same for everybody, and ask the registries about your packages by name |

## The code

About 24,000 lines in 399 Python modules, plus 2,400 lines of deprecation data and 2,300 lines of JavaScript and
CSS for the dashboard. Every Python module is at most 100 lines, and no function is more complex than 10 branches.
A test and Ruff enforce both, so each file does one job.

### How the packages fit together

```mermaid
flowchart TB
    subgraph SHOW["What people and programs use"]
        UI["<b>ui/</b><br/><small>the dashboard</small>"]
        CLI["<b>cli/</b><br/><small>one file per command</small>"]
        MCP["<b>assistants/</b><br/><small>the MCP server</small>"]
    end

    subgraph DO["What puts it together"]
        AUDIT["<b>audit/</b><br/><small>problems, the score, saved days</small>"]
        FIX["<b>fix/</b><br/><small>the copy, the change, the branch</small>"]
        MIG["<b>migrate/</b><br/><small>eight recipes</small>"]
        VER["<b>verify/</b><br/><small>your tests, in Docker</small>"]
    end

    subgraph FIND["What finds problems"]
        DEP["<b>deprecations/</b><br/><small>153 entries, each with a source</small>"]
        ADV["<b>advisories/</b><br/><small>the daily security list</small>"]
        OWN["<b>yourcode/</b><br/><small>keys, queries, certificates,<br/>workflows</small>"]
        RUN["<b>runtimes/</b><br/><small>Python, Node.js, Java</small>"]
        LIC["<b>licences/</b><br/><small>what each one asks</small>"]
    end

    subgraph READ["What reads"]
        SCAN["<b>scanner/</b><br/><small>one part per language,<br/>and the manifests</small>"]
        PACK["<b>packages/</b><br/><small>every package, and what<br/>brings it in</small>"]
        REG["<b>registry/</b><br/><small>PyPI, npm, Maven Central</small>"]
        KA["<b>known_apis/</b><br/><small>108 providers</small>"]
    end

    UI --> AUDIT
    UI --> FIX
    CLI --> AUDIT
    CLI --> MIG
    MCP --> AUDIT
    FIX --> AUDIT
    FIX --> MIG
    FIX --> VER
    AUDIT --> DEP
    AUDIT --> ADV
    AUDIT --> OWN
    AUDIT --> RUN
    AUDIT --> LIC
    AUDIT --> PACK
    AUDIT --> REG
    MIG --> DEP
    DEP --> SCAN
    OWN --> SCAN
    RUN --> SCAN
    PACK --> SCAN
    SCAN --> KA

    classDef box fill:#ffffff,stroke:#7884aa,color:#101a3a
    classDef main fill:#e9eeff,stroke:#2b59ff,stroke-width:2px,color:#101a3a
    classDef out fill:#fff1e2,stroke:#df6710,color:#101a3a
    class SCAN,PACK,REG,KA,DEP,ADV,OWN,RUN,LIC box
    class AUDIT,FIX,MIG,VER main
    class UI,CLI,MCP out
```

`output/` turns a result into text, JSON, Markdown, SARIF or HTML, and `theme/` holds the colours and fonts.

Each language scanner is one visitor class built in layers, one per file: `base` (scopes, lookup, recording),
then resolution, bindings, imports, statements, definitions, calls and references. **Each layer only calls the
layers below it**, so a file can be read on its own. The only exception is the `visit` dispatcher, which finds
`_visit_<node type>` handlers by name.

### Data model

**What the scanner finds.** `ScanReport` holds one `ApiUsage` per provider and ecosystem. Each has the
`Dependency` that a manifest declares, the one a lockfile pins, and its `CallSite`s (file, line, symbol, kind).
`KnownApi` is the registry entry that matched it.

`CallSite.kind` is `import`, `call`, `reference` (an SDK attribute, constant or exception, such as
`openai.api_key = ...` or `ChatModel.GPT_4O`) or `http` (a raw HTTP call to a known API URL).

`ecosystem` is `pypi` (Python), `npm` (JavaScript/TypeScript) or `maven` (Java, through Maven or Gradle). A
repository that uses OpenAI from both Python and TypeScript gets two `ApiUsage` entries, because each SDK has its
own versions, deprecations and migrations. Base URLs live once per provider in `BASE_URLS`, so raw HTTP calls are
found in every language.

**What the audit gives.** `Audit` holds a list of `Problem`s, whatever kind they are. A problem has an `id` that
stays the same from scan to scan (`security:npm:axios`), a kind, how serious it is, why it matters, its `places`,
what fixes it, whether the fix breaks something, and the page that says so. `state()` changes only when the
problem does, so an ignored problem comes back when it gets worse.

### `deprecify audit`, step by step

1. `check()` scans the code. An `ImportFinder` hook reads the same files for every import, of any
   package, so nothing is read twice.
2. `packages.read()` reads the lockfiles and manifests into one inventory: each package's name,
   version, file, and what it requires, so `Paths` can say what brings it in.
3. `advisories.get()` returns the security list, downloaded first when the last look was before
   today. Each entry is compared by its registry's own version order: `packaging` for PyPI, semver
   for npm, and Maven's rules, which are in `maven_versions.py`.
4. `stock.take()` finds what the project is built on. `registry.look_up()` asks PyPI, npm and Maven
   Central about each public package, 16 at a time, and keeps the answers; `private.py` decides who is
   never asked for. `packages.unused()` and `runtimes.find()` add unused packages and old languages.
5. `yourcode/` looks at your own code, in the files that Git has: `keys.py` for keys, `flow.py` for text
   that goes from a user to a database query, and `workflows.py`. `keys.mask()` hides a key in every line
   of code that leaves this step.
6. `shutdowns.py`, `security.py`, `own_code.py`, `outdated.py`, `licences.py` and `unused.py` turn all of it into
   `Problem`s. `packages.py` makes the rows for the chart and the lists, `codemap.py` the boxes.
7. The score is worked out, the day is saved, and the terminal, JSON, SARIF, Markdown, the one-file
   report, the Action, the assistants and the dashboard all show the same `Audit`. `since()` compares it
   with an earlier one: only a kind of problem that was looked for before can be new.

### Fix it, step by step

`fix.Job` runs one fix in the background, and the page asks how far it is.

1. `snapshot.take()` writes the last commit to a temporary folder, with an index of its own, so the
   repository isn't touched. Files with secrets are left out.
2. `make()` runs the recipes on that copy, then `upgrade/` edits each manifest that asks for the
   package: in the way the old version was written, and to the closest version that is good.
3. `locking.update()` runs each lockfile's own package manager in the container.
4. `after.left()` audits the changed copy, so "fixed" was checked and not assumed.
5. `testing.check()` runs the tests on both copies. Only a run in which every test that passed before
   still passes is called *passed*.
6. `save.to_branch()` writes the commit with Git's own low-level commands: no checkout, no stash, no
   hooks. `save.patch()` does the same for a folder without Git.

**What each licence asks** is in `licences/kinds.toml`: 10 kinds of licence, what each lets you do, and
the answer for a team, a website and an installed app. `expression.py` reads choices such as
`MIT OR GPL-2.0`, and the kindest choice counts. `texts.py` tells a licence by the words of its own file
when a package doesn't name one.

**`compare()`** reads two versions of a package from its registry: a wheel, a tarball or a jar. Only
the parts it needs are downloaded, and nothing is unpacked to disk. `uses.py` lists the names that the
code takes from the package, and each language has its own way to see whether a version still has them.

**Where the security list comes from.** Every night, `workflows/advisories.yml` runs
`tools/advisories/build.py`: it reads OSV.dev's public files for the three registries (about 265,000
entries), joins the entries that describe one problem under several names, keeps what the check
needs, and publishes one 3.5 MB file with its SHA-256 as the files of a release. A list that shrank by
more than a tenth isn't published. `benchmarks/security.py` compares Deprecify's answers with
OSV.dev's own.

### `deprecify scan`, step by step

1. Walk the repository, skipping `SKIP_DIRS` (`.git`, `node_modules`, `.venv`, build
   folders) and any `--exclude` globs.
2. Parse every `.py`, `.js`/`.ts` and `.java` file (Python's `ast`, tree-sitter for the
   rest) and visit it, matching imports, Java names and URLs against the registry.
   Unreadable files and Python syntax errors go to `report.errors`; tree-sitter recovers
   from errors, so broken JavaScript or Java still gives results.
3. Read manifests and lockfiles and attach declared and locked versions. Lockfile pins
   attach only to APIs the code uses or a manifest declares.
4. Print text (five places per API unless `--all`), JSON, Markdown or HTML.

### How a call site is resolved

All three scanners follow the same rules: track what each name stands for,
record a call only when its head resolves to an SDK, and skip anything that
can't be resolved rather than guess. The code is parsed, never imported or run.

#### Python

`_Visitor` walks the syntax tree with a stack of scopes (module, class,
function), keeping a map from local names to the fully qualified SDK symbol
they stand for. Function bodies are read after the code around them, the way
Python looks names up when a function runs, so a client defined below a
function is still found. A name rebound to something unknown stops counting
as an SDK object; anything that can't be resolved is skipped, never guessed.

| Pattern | Example | Resolved symbol |
|---|---|---|
| Plain import | `import stripe` then `stripe.Charge.create()` | `stripe.Charge.create` |
| Aliased import | `import openai as oa` then `oa.Completion.create()` | `openai.Completion.create` |
| From-import | `from stripe import Customer` then `Customer.retrieve()` | `stripe.Customer.retrieve` |
| Client variable | `client = OpenAI()` then `client.chat.completions.create()` | `openai.OpenAI().chat.completions.create` |
| Chained constructor | `OpenAI().models.list()` | `openai.OpenAI().models.list` |
| Client on `self` | `self.client = OpenAI()` in `__init__`, used in any method | `openai.OpenAI().chat.completions.create` |
| Dataclass field | `client: stripe.StripeClient` then `self.client.charges.create()` | `stripe.StripeClient().charges.create` |
| Annotated variable | `client: OpenAI = OpenAI()` | `openai.OpenAI()` |
| Annotated parameter | `def handler(c: Optional[OpenAI])` then `c.models.list()` | `openai.OpenAI().models.list` |
| Context manager | `async with anthropic.AsyncAnthropic() as c:` | `anthropic.AsyncAnthropic().messages.create` |
| Walrus and tuples | `if (sc := stripe.StripeClient(k)):` / `a, b = OpenAI(), Stripe()` | `stripe.StripeClient().customers.create` |
| Submodule SDK | `import google.genai` then `google.genai.Client()` | `google.genai.Client` |
| Submodule from-import | `from google import genai`, `from google.cloud import storage` | `google.genai.Client`, `google.cloud.storage.Client` |
| Namespace precision | `import google.genai` then `google.auth.default()` | ignored (not the Gen AI SDK) |
| SDK attribute | `openai.api_key = "..."` | `openai.api_key` (reference) |
| SDK exception | `except openai.error.RateLimitError:` | `openai.error.RateLimitError` (reference) |
| Static reference | `isinstance(x, stripe.Charge)`, `kinds = (openai.types.A, openai.types.B)` | `stripe.Charge` (reference) |
| Type annotation | `def f(part: genai.types.Part) -> openai.types.Completion` | both recorded as references |
| Raw HTTP call | `requests.post(f"{STRIPE}/refunds")` with `STRIPE = "https://api.stripe.com/v1"` | `POST https://api.stripe.com/v1/refunds` (http) |
| Rebound name | `client = OpenAI()` then `client = make_other()` | later calls ignored |
| `None` placeholder | `client = OpenAI()` then `client = None` | still followed (placeholders are common) |
| Relative import | `from .stripe import helper` | ignored (your own module) |
| Python built-ins | `error.__cause__ = e` on an SDK exception | ignored (the language, not the SDK) |

#### JavaScript and TypeScript

Parsed with tree-sitter's JavaScript, TypeScript and TSX grammars. A default
import, a namespace import and `require()` all stand for the package itself,
so `new OpenAI()` is `new openai` and calls on the client are
`openai().chat.completions.create`. A call chain is recorded once, as a whole;
`.then()`, `.catch()` and `.finally()` don't count as part of it.

| Pattern | Example | Resolved symbol |
|---|---|---|
| Default import | `import OpenAI from "openai"`, `client = new OpenAI()`, `client.chat.completions.create()` | `openai().chat.completions.create` |
| Named import | `import { S3Client } from "@aws-sdk/client-s3"` then `new S3Client({}).send(cmd)` | `@aws-sdk/client-s3.S3Client().send` |
| Namespace import | `import * as AWS from "aws-sdk"` then `new AWS.S3().getObject()` | `aws-sdk.S3().getObject` |
| CommonJS | `const { OpenAI } = require("openai")`, `require("x").default` | `openai.OpenAI`, the package |
| Dynamic import | `const { default: Groq } = await import("groq-sdk")` | `groq-sdk` |
| TypeScript import | `import Stripe = require("stripe")`, `import type { X } from "openai"` | recorded as imports |
| Re-export | `export { toFile } from "openai"` | recorded as an import |
| Class field | `client = new OpenAI()` then `this.client.files.list()` | `openai().files.list` |
| `this.x =` in any method | assigned in `constructor`, used in a method defined earlier | followed |
| Constructor local and getter | `const c = new OpenAI(); this._client = c;` and `get client() { return this._client }` | followed |
| Parameter property | `constructor(private readonly stripe: Stripe)` | `stripe().charges.create` |
| Type annotation | `function f(c: OpenAI \| null)` then `c?.models.list()` | `openai().models.list` |
| Arrow functions | `handler = async () => this.client.x()` keeps the class's `this` | followed |
| Static reference | `e instanceof Stripe.errors.StripeCardError`, `class X extends OpenAI` | reference |
| Qualified TypeScript type | `let event: Stripe.Event`, `type T = Anthropic.Beta.BetaMessage` | reference |
| Built-in properties | `err.name = "..."`, `S3Client.prototype` | `name` ignored; `prototype` counts as the class |
| Compiled TypeScript | `(0, openai_1.toFile)(buf)` | `openai.toFile` |
| Raw HTTP | ``fetch(`${BASE}/refunds`, { method: "POST" })``, `axios.create({ baseURL })`, `new URL(path, base)` | `POST https://api.stripe.com/v1/refunds` (http) |
| Shadowing | a parameter or variable reusing the name, or `client = makeOther()` | later calls ignored |

#### Java

Parsed with tree-sitter's Java grammar. Java declares types, so a variable's
declared type says what it is, and imports map simple class names to full ones.
Symbols use the full class name, with `()` marking an instance or a call result.

| Pattern | Example | Resolved symbol |
|---|---|---|
| Static call | `import com.stripe.model.Charge;` then `Charge.create(params)` | `com.stripe.model.Charge.create` |
| Builder chain | `ChatCompletionCreateParams.builder().model(m).build()` | `...ChatCompletionCreateParams.builder().model().build` (once) |
| Typed field or parameter | `private final OpenAIClient client;` then `client.chat().completions().create(p)` | `com.openai.client.OpenAIClient().chat().completions().create` |
| `var` | `var c = OpenAIOkHttpClient.fromEnv();` | `...OpenAIOkHttpClient.fromEnv()` |
| Declared types win | `String s = client.models().list().toString();` then `s.length()` | `s` is a String, not an SDK object |
| Other bindings | records, for-each, try-with-resources, `instanceof X x` patterns, anonymous classes | followed |
| Lambda on an SDK result | `client.getProperties().subscribe(r -> r.getBlobType())` | `...BlobAsyncClient().getProperties()[].getBlobType` (`[]`: the value it delivers) |
| Typed container | `List<EmbeddingMatch<TextSegment>> m;` then `m.forEach(x -> x.score())`, `m.get(0).score()` | `dev.langchain4j.store.embedding.EmbeddingMatch().score` |
| SDK callback | `s3.putObject(b -> b.bucket(name).key(key), body)` | `...S3Client().putObject(λ).bucket().key` |
| Plain Java on SDK values | `client.listBlobNames().forEach(n -> n.length())`, `future.join()`, `piece.array()` | not SDK uses; after `.map(...)` elements aren't followed |
| Wildcard import | `import com.stripe.model.*;` then `Charge.create(p)` | resolved only when unambiguous (one SDK wildcard; not a JDK, imported or repository class) |
| Same-package class | a sample in `package com.azure.storage.blob;` using `BlobClient` with no import | `com.azure.storage.blob.BlobClient` |
| Repository's own classes | `dev.langchain4j.example.Util`, declared in the scanned repository | ignored, even inside an SDK's namespace |
| `Object` / `Throwable` methods | `e.printStackTrace()`, `x.call().toString()` | not SDK uses (`x.call()` is recorded) |
| Fully qualified | `com.stripe.Stripe.apiKey = "..."` | `com.stripe.Stripe.apiKey` (reference) |
| Static import | `import static com.stripe.Stripe.apiKey;` | recorded and resolved |
| Constants and exceptions | `ChatModel.GPT_4O`, `catch (CardException e)`, `Charge::retrieve` | reference |
| Raw HTTP | `URI.create(BASE + "/charges")`, `rest.postForObject(url, ...)`, `webClient.post().uri(url)`, `new HttpGet(url)` | `POST https://api.openai.com/v1/...` (http) |
| Shadowing | a local or parameter with the same name as a field | the local wins |

### Manifest parsing

| File | What's read | Notes |
|---|---|---|
| `requirements*.txt`, `requirements/*.txt` | One PEP 508 requirement per line | Comments, `-r` / `-e` options and URL requirements are skipped. Extras and environment markers are stripped. |
| `pyproject.toml` | `[project]` dependencies and optional dependencies, `[dependency-groups]` | Parsed with the standard library's `tomllib`. |
| `pyproject.toml` | Poetry `dependencies`, `dev-dependencies` and groups | String and table forms; `python` is ignored. |
| `setup.cfg` | `install_requires`, `[options.extras_require]` | `configparser`, no interpolation. |
| `setup.py` | Literal `install_requires` and `extras_require` in `setup()` | **Read as a syntax tree, never executed.** |
| `Pipfile` | `[packages]`, `[dev-packages]` | `"*"` means no version constraint. |
| `uv.lock`, `poetry.lock`, `Pipfile.lock` | Every pinned package and version | Shown as `locked` next to what you declared. |
| `package.json` | `dependencies`, `devDependencies`, `peerDependencies`, `optionalDependencies` | Shown as `openai@^4.20.0`. |
| `package-lock.json`, `npm-shrinkwrap.json` | Every installed package (lockfile versions 1 to 3) | Nested `node_modules` paths are handled. |
| `yarn.lock` | Yarn 1 and Yarn Berry entries | Read line by line. |
| `pnpm-lock.yaml` | Package keys (lockfile versions 5 to 9) | No YAML library needed. |
| `pom.xml` | `<dependencies>`, `<dependencyManagement>` (BOMs), profiles | `${properties}` resolved. **Files with entity declarations are refused.** |
| `build.gradle`, `build.gradle.kts` | `"group:artifact:version"` strings and the `group:, name:, version:` form | **Read as text, never run.** Commented lines are skipped. |
| `gradle/libs.versions.toml` | `[libraries]`, with `version.ref` resolved | Gradle version catalogs. |
| `gradle.lockfile` | Every locked dependency | Shown as `locked`. |

Package names are compared the way each registry does: PEP 503 normalisation on
PyPI (so `Slack_SDK`, `slack.sdk` and `slack-sdk` match), case-insensitive names
on npm and Maven. Lockfile pins attach only to an SDK in the same ecosystem.

### `deprecify check`, step by step

1. Load the knowledge base: the TOML files shipped with Deprecify, plus any `--kb`
   files. A malformed file stops the run, naming the file and the entry.
2. Scan the repository as above, collecting quoted model IDs from every source file in
   the same pass, then from `.env`, YAML, TOML, INI and properties files.
3. Match SDK symbols, HTTP endpoints, whole SDKs past end of support, and model IDs
   (only in repositories that use an AI API). With a lockfile or an exact pin, say
   whether a removal breaks your version now or when you upgrade.
4. Sort findings most urgent first, print text, JSON, Markdown, SARIF or HTML, and exit
   with code 1 if `--fail-on` matches.

How an entry finds code:

| Entry field | Matches | Example |
|---|---|---|
| `symbols.pypi`, `.npm`, `.maven` | Call sites in that language, in the scanner's own notation. `*` is any text inside one dotted part, `**` any text at all. A pattern also matches longer paths (`openai.ChatCompletion` matches `openai.ChatCompletion.create`) but never a longer name (`files.upload` never matches `files.uploadV2`). Import statements count too. | `"openai.*.beta.assistants"`, `"com.openai**.beta().threads"` |
| `symbols.http` | Raw HTTP calls whose URL starts with the endpoint, in any language | `"https://api.openai.com/v1/assistants"` |
| `models` | Quoted model IDs in code, with or without the provider's own prefix (`"openai/gpt-4o"`, `"openai:gpt-4o"`, `"models/gemini-2.0-flash"`). Bedrock and Vertex IDs are left out: they retire on their own schedules. | `["gpt-4-32k", "gpt-4-32k-0613"]` |
| `sdks` | Every use of the provider's SDK in that ecosystem, or the manifest line that declares it | `["npm"]` for `aws-sdk` (v2) |
| `removed_in` | The SDK version that removed it. With the version your lockfile or an exact pin sets, the finding says whether your code fails now or when you upgrade | `removed_in.pypi = "1.0.0"` |
| `versions` | The SDK versions the entry is about. When the pinned version is outside them, the entry is skipped | `versions.pypi = ">=0.27, <1.0"` |

Model IDs are also looked for in configuration files: `.env`, YAML, TOML, INI,
`.cfg`, `.conf` and `.properties`. Comment lines and trailing comments, lockfiles,
recorded HTTP traffic (`cassettes`, `snapshots`), issue templates and files over
256 KB are skipped. JSON is skipped too: in repositories it is mostly data.

Deadlines are judged on `--as-of` (default: today) and grouped as **overdue**,
**within 30 days**, **within 90 days**, **later** or **no date set**.

### Knowledge-base entry format

One TOML file per provider in
[`src/deprecify/deprecations/data/`](../src/deprecify/deprecations/data). TOML needs
no extra dependency, and its dates are real dates.

```toml
provider = "openai"

[[deprecation]]
id = "openai-assistants-api"
title = "The Assistants API shuts down"
kind = "shutdown"                 # shutdown, removal, end-of-support or deprecation
announced = 2025-08-26
sunset = 2026-08-26
replacement = "The Responses API and the Conversations API."
source = "https://developers.openai.com/api/docs/deprecations"   # required
symbols.pypi = ["openai.*.beta.assistants", "openai.*.beta.threads"]
symbols.npm = ["openai**.beta.assistants", "openai**.beta.threads"]
symbols.http = ["https://api.openai.com/v1/assistants", "https://api.openai.com/v1/threads"]
examples.pypi = '''
from openai import OpenAI
OpenAI().beta.assistants.create(model="gpt-4o")
'''
safe.pypi = '''
from openai import OpenAI
OpenAI().responses.create(model="gpt-4o", input="Hello")
'''
```

For a model, `[deprecation.replacements]` names the one new ID when the provider gives exactly one,
and `[deprecation.options]` lists them when it gives several for the same use, so that a person can
choose: `"gpt-image-1" = ["gpt-image-2.5-sunburst", "gpt-image-2.5-flare"]`. Every ID has to be in the
entry's own `replacement` text.

**Every entry is tested against real code.** The test suite runs each
`examples` snippet through the real scanner and requires the entry to be found,
runs each `safe` snippet and requires it not to be, and checks that every listed
model ID is found. Unknown keys, a missing `source`, a non-`https` link,
duplicate IDs and dates in the wrong order are rejected when the file loads.

### The reports on the website

The website shows the real dashboard, from the same files, on reports saved as JSON.

- **Explore:** `tools/explore.py` audits twelve public projects at exact commits. `public()` then takes
  out what isn't public already: weaknesses in the project's own code, keys, and what its licences
  mean for it. A test reads the written files again. A workflow makes them every Monday, and a person
  reviews the pull request.
- **The example:** `tools/example/project.toml` is a small app with one of every kind of problem.
  `make.py` writes it out with lockfiles from the day it names, audits it, works out one year of
  history from the dates of the public notices, and runs every fix and its tests in Docker. The page
  plays those answers back, so Fix it works without a server.
- **The pages** are React, rendered to HTML when the site is built. `docs/GUIDE.md` becomes a page too,
  so the guide exists once. The build checks every link and every `#section`.

## Tech stack

| Layer | What it uses |
|---|---|
| Language | Python 3.12+. Scans Python, JavaScript/TypeScript and Java |
| CLI | [Typer](https://typer.tiangolo.com/): `audit`, `notices`, `scan`, `check`, `diff`, `migrate`, `ui`, `apis`, `deprecations`, `mcp`, `assistants`, `key`, `agent-check`, `kit` |
| Dashboard | [Starlette](https://www.starlette.io/) and [uvicorn](https://www.uvicorn.org/), on 127.0.0.1. The page is plain HTML, CSS and JavaScript: no build step, no Node, nothing loaded from the web. One theme file for it, the HTML reports and the website |
| Knowledge base | TOML read with the standard library's `tomllib`; 153 entries, each with a source and tested examples. A daily workflow watches 45 providers' deprecation pages and opens a pull request with new dates, model IDs and API paths. API providers' migration kits add their own entries (`--kit`) |
| Security data | [OSV.dev](https://osv.dev), made into one small file each night by a GitHub Actions job and checked on your computer; versions are ordered by [packaging](https://packaging.pypa.io/) for PyPI, and by code here for npm and Maven |
| Code analysis | Standard-library `ast` for Python; [tree-sitter](https://tree-sitter.github.io/) with the JavaScript, TypeScript and Java grammars, across files for JavaScript modules and Java's own factory methods; [LibCST](https://github.com/Instagram/LibCST) for Python rewrites, and edits to tree-sitter's tree for JavaScript, TypeScript and Java, both keeping formatting and comments |
| Manifests | `tomllib`, `json`, `configparser`, `xml.etree`, `ast` and a PEP 508 parser: 16 formats across PyPI, npm and Maven/Gradle, including 7 lockfiles |
| API specs | OpenAPI 3.0 / 3.1 in JSON or YAML ([PyYAML](https://pyyaml.org/), C loader), `$ref` resolution, a client-side diff of operations, parameters, bodies, responses and authentication. Changes are linked to call sites: raw HTTP calls by URL, SDK calls by method name, and request fields written out in the call |
| Verification | [Docker](https://www.docker.com/) with the pinned [uv](https://docs.astral.sh/uv/) images: a read-only container, no added privileges, a non-root user, no host environment, and no network for the tests. [pytest](https://pytest.org/) under [coverage.py](https://coverage.readthedocs.io/) with per-test contexts. Node (`node:*-bookworm-slim`), Maven and Gradle images for JavaScript and Java, with Jest/Vitest/Istanbul, lcov and [JaCoCo](https://www.jacoco.org/) coverage. A mock API server built from an OpenAPI spec, standard library only |
| LLM fallback | Claude (`claude-opus-5-5`) through the [Anthropic SDK](https://github.com/anthropics/anthropic-sdk-python), in the optional `ai` extra; your own key or `ant auth login`; [keyring](https://github.com/jaraco/keyring) for a saved key |
| Integrations | SARIF 2.1.0 for GitHub code scanning, Markdown for PR comments and descriptions, `--fail-on` exit codes. A composite GitHub Action (`action.yml`). An MCP server on the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), in the optional `mcp` extra |
| Packaging | [hatchling](https://hatch.pypa.io/) with versions from git tags, [uv](https://docs.astral.sh/uv/); every merge to `main` that changes the package is released to PyPI through trusted publishing |
| Quality | [Ruff](https://docs.astral.sh/ruff/) lint + format, [pytest](https://pytest.org/) with coverage on [Codecov](https://codecov.io/gh/Deprecify-Labs/deprecify), [codespell](https://github.com/codespell-project/codespell), [pre-commit](https://pre-commit.com/) hooks (tests on push), [accuracy benchmark](../benchmarks/RESULTS.md) on 57 open-source projects |
| CI | GitHub Actions: every pre-commit hook plus a secret scan of the whole git history; one job per system: tests on Python 3.12 and 3.14 on Linux, 3.12 on Windows and 3.14 on macOS, then the built wheel installed with pip, pipx and uv and the Action run on each; the website's tests and build |
| Security | [gitleaks](https://github.com/gitleaks/gitleaks) on every commit and over the whole history in CI, private vulnerability reporting; a project's tests run in a sandbox, without its secrets files |
| Docs | Markdown in this repository, and [deprecify.pages.dev](https://deprecify.pages.dev): plain pages made from React when the site is built, on Cloudflare Pages, with no script, font or picture from another site |

Runtime dependencies: **Typer**, **PyYAML**, **LibCST**, **packaging**, **tree-sitter** with its JavaScript,
TypeScript and Java grammars, and the dashboard's server, **Starlette** and **uvicorn**. All ship
prebuilt wheels, so nothing is compiled on install. AI fixes need the `ai` extra: the **Anthropic SDK**
and **keyring**. The Anthropic SDK depends on the OpenTelemetry API package, which records and sends
nothing unless a program sets up tracing; Deprecify doesn't.

## Repository structure

```text
src/deprecify/                 Every Python module is at most 100 lines (a test checks)
  models.py                    ScanReport, ApiUsage, Dependency, CallSite
  cli/                         Typer app: one file per command, plus shared options
  output/                      Text, Markdown, JSON, SARIF and HTML renderers
  known_apis/                  108 providers: model.py, one file per category, matching
  deprecations/                check(), loader, validation, matching, deadlines
    data/*.toml                153 knowledge-base entries, one file per provider
  openapi/                     diff(): load specs, resolve $ref, compare from a client's side
  links/                       link(): which calls each spec change reaches, and the fields they send
  migrate/                     migrate(): the engine, the changed files, manifests, and recipes/ (Python with LibCST;
                               openai_node/ and aws_s3/ edit tree-sitter's tree: treeedits.py)
  verify/                      verify(): copy, install, run the tests before and after, label each change;
                               one toolchain each for Python, Node and Java (Maven, Gradle)
  fix/                         Fix it: the clean copy, the change, the lockfiles, the tests, the branch;
                               upgrade/ moves a package in every kind of manifest
  ai/                          AI fixes: the model, limits, keys, the prompt, splicing the reply in
  mock/                        A mock API from an OpenAPI spec, standard library only: answers, checks
                               required fields, logs requests
  agentcheck/                  agent-check: tasks, docs, agents (Claude, recorded), runs, scoring
  kit/                         Migration kits: loading, the rename recipe, drafts from two specs, the workflow
  assistants/                  The MCP server, its tools, and setup for each AI assistant
  textfile.py                  Read and write files in their own encoding (UTF-8, UTF-16)
  advisories/                  The security list: the daily download, version order, what an entry covers
  packages/                    Every package of a repository: lockfiles, manifests, imports, and what
                               brings each one in
  registry/                    What PyPI, npm and Maven Central say about a package, and the answers kept
  licences/                    What each licence asks, the project's rules, and the notices file
  runtimes/                    Python, Node.js and Java: the version a project uses and when it ends
  yourcode/                    Checks on your own code: keys, unsafe queries, certificates, workflows
  compare/                     compare(): the names your code uses, in the old and the new version
  audit/                       audit(): every problem in one shape, the health score, deprecify.toml,
                               and saved days. The dashboard shows its report and nothing else
  theme/                       The colours, letters and fonts of the dashboard and the reports
  ui/                          deprecify ui: the server, its token check, and the page in static/;
                               onefile.py puts the whole page in one HTML file
  settings.py, places.py       This computer's settings, and where Deprecify keeps its own files
  dates.py                     Dates written in prose, shared by diff and the watcher
  scanner/
    core.py, files.py          scan(): walk the repo, read each file once, call hooks
    dependencies.py            Attach declared and locked versions to what was found
    tree.py                    tree-sitter helpers the JavaScript and Java visitors share
    python/                    stdlib ast visitor, built in 7 layers
    javascript/                tree-sitter visitor for JS/TS, built in 12 layers
    java/                      tree-sitter visitor for Java, built in 10 layers
    manifests/                 PyPI, npm and Maven/Gradle manifests and lockfiles
tests/                         One file per area, such as test_python_scanner.py, test_check.py,
                               test_audit.py and test_dashboard.py; recipes/ holds a small
                               repository before and after each recipe
.github/
  workflows/ci.yml       Hooks, a history secret scan, tests and installs on Linux, macOS and Windows,
                         the Action on all three, the website
  workflows/release.yml  Build and publish to PyPI (trusted publishing) after a merge to main
  workflows/advisories.yml  Nightly, and when it changes: make the security list, publish it as a release
  workflows/explore.yml  Weekly: make the reports on the website again, open a pull request
  workflows/watch-changelogs.yml  Daily: compare providers' deprecation pages, open a PR
  ISSUE_TEMPLATE/        Forms: a bug, a wrong result, an API to add
tools/changelog_watch/   Read deprecation pages, keep their facts, report what's new
tools/advisories/        Make the nightly security list from OSV.dev's data
tools/                   Also: release.py (version bumps), smoke_install.py (CI's install check),
                         website_data.py (the site's dates), explore.py and explore.toml (the reports
                         on public projects), example/ (the example project and its recorded fixes),
                         dashboard_images.py (the dashboard's pictures, for the website, the README and
                         the guide), brand_images.py (the README's two pictures and the share picture)
watch/facts/             Dates, model IDs and API paths last seen on each page
benchmarks/
  corpus.toml            57 repositories pinned to exact commits
  run.py, review.py      Fetch, scan and build review sheets (code is parsed, never run)
  RESULTS.md, review/    How accurate it is, with every row that was read
  openapi_history.py     deprecify diff on four pinned changes to OpenAI's published spec
  security.py            Our answers about known security problems against OSV.dev's
  spec_links.py          Calls in four pinned repos linked to OpenAI's and Stripe's specs
  migrate_real.py        scrapeghost migrated from openai 0.x to 1.x, its tests run before and after
action.yml, action/        The GitHub Action: check or audit (SARIF, summary, comment) and migrate (pull
                         requests)
hatch_build.py           The README for PyPI, with whole addresses for its links
Dockerfile               The dashboard for a team server (password required)
docs/                    The guide, the architecture, known limitations, images/ and brand/
website/                 deprecify.pages.dev: plain pages made from React, the guide, and the dashboard
                         on saved reports. public/shots/ has the pictures of the dashboard
CONTRIBUTING.md          Setup, adding an API, pre-PR checks
ACCESSIBILITY.md         What we aim for, what is tested, and how to report a barrier
SECURITY.md              Private vulnerability reporting
CODE_OF_CONDUCT.md       How we treat each other, and how to report a problem
LICENSE, NOTICE          Apache 2.0
```

## Development and testing

```bash
git clone https://github.com/Deprecify-Labs/deprecify.git
cd deprecify
uv sync
uv run pytest
```

The suite has about 1,160 tests, and 11 of them wait for you to ask (they need Docker or Node.js). They cover
the scanners, the manifests, every deprecation run against real code, the security list, the checks on your own
code, licences, the health score, every recipe against its fixtures, Fix it and its branches, `migrate --apply`
failing safely, the dashboard (with a real server), the CLI and its formats, every link in the documents, and
UTF-8 everywhere so Windows behaves like Linux.

Pre-commit hooks, optional locally and run in CI. On commit: file hygiene, YAML/TOML/JSON checks,
`uv.lock` in sync with `pyproject.toml`, Ruff lint and format, spelling (codespell) and secret
scanning (gitleaks). On push: the test suite.

```bash
uv tool install pre-commit
pre-commit install            # installs the commit and push hooks
pre-commit run --all-files    # run every hook on every file
```

### Quality gates

Every push to `main` and every pull request runs these jobs. A newer push to the same pull request cancels the
older run.

| Job | What it checks |
|---|---|
| `website` | The website's tests, types and build, which fails on a link that leads nowhere |
| `pre-commit` | Every commit hook on every file, and secrets anywhere in the git history |
| Linux with Python 3.12 and 3.14, macOS with 3.14, Windows with 3.12 | The test suite with the locked dependencies, and its coverage |
| The same Linux 3.14, macOS and Windows jobs | The built wheel, installed with pip, pipx and uv, then used: `check`, `audit`, `migrate --apply` and the dashboard. Then the GitHub Action on a small project |

The tests run on the oldest and the newest supported Python, because the scanner reads Python with the version
that it runs on. The workflow has read-only rights to the repository. A merge to `main` that changes the package
runs the same checks, builds it and publishes it to PyPI through trusted publishing, with no stored token.
