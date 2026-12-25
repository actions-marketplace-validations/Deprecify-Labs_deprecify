# Known limitations

What Deprecify can't do yet, so you know when to look for yourself. Each one is a choice to miss
something rather than guess: a finding Deprecify reports should be real.

## What it runs on

| | Supported |
|---|---|
| **Python** | 3.12, 3.13 and 3.14. CI tests 3.12 and 3.14, the two ends |
| **Systems** | Linux, macOS and Windows. CI runs the tests on all three, and installs with pip, pipx and uv on each |
| **Code it reads** | Python, JavaScript, TypeScript and Java, and their manifests and lockfiles |
| **Needs nothing else** | `ui`, `audit`, `notices`, `scan`, `check`, `migrate` (without `--verify`), `diff`, `deprecations`, `apis` |
| **Needs Docker** | Fix it, for lockfiles and tests; `migrate --verify` (unless `--sandbox local`); `agent-check` |
| **Needs an extra** | AI fixes (`ai`), the MCP server (`mcp`) |
| **`--sandbox local` on Windows** | needs `sh`, from WSL or Git Bash |

## Experimental

These work and are tested, but haven't been used enough for their output or options to be
promised yet. They are outside [what 2.0 promises](GUIDE.md#what-20-promises):

- **AI fixes** (`migrate --allow-llm`) and **`agent-check --agent claude`**: tested with a fake
  model and recorded runs; no run against Anthropic's API has been made yet.
- **Migration kits** (`deprecify kit`, `--kit`): a prototype that fixes renames only.
- **`--mock`**: Python projects only.
- **The MCP server's tools** (`deprecify mcp`): their names and answers may still change.

## Finding code

| Limitation | Consequence |
|---|---|
| **No cross-module tracking** | A client created in `clients.py` (or `client.ts`) and imported elsewhere is found where it's created, but calls through it in other files are missed unless they're typed (`def f(client: OpenAI)`, `f(client: OpenAI)`, `OpenAIClient client`). |
| **Factories aren't followed** | `client = make_client()` hides the name unless the result is typed where it's used. In Java, a declared type is enough. |
| **Untyped parameters** | `def f(container): container.query_items()` isn't followed: the parameter's type isn't written down. Java lambda parameters are followed when the receiver is known (see below). |
| **Unresolved Java receivers** | A lambda is only followed when the object it's passed to resolves. With a factory method (`getEc2AsyncClient().createVpc(...).thenCompose(r -> ...)`) or an ambiguous wildcard, neither is followed. After `.map(...)` the element type is unknown. |
| **Wrappers and dynamic imports** | `instructor.from_openai(client)`, `pytest.importorskip("google.genai")` and lazy `import()` helpers hide the SDK. |
| **Source order, not control flow** | Within a scope, the last assignment above a line wins. Different branches of an `if` aren't told apart. |
| **HTTP detection needs a static URL** | URLs built at runtime (from config files or environment variables) aren't matched. Constants, f-strings, template literals, `+`, `urljoin`, and `??` / `\|\|` fallbacks are. |
| **Ambiguous Java wildcards** | With two SDK wildcard imports, or one plus a non-JDK wildcard, names aren't guessed. |
| **Newest Python syntax** | Python files are parsed by the Python running Deprecify, so Python 3.14 syntax (`except A, B:`) needs Deprecify on Python 3.14. Such files are listed as errors. |
| **Generated and bundled code** | `.d.ts`, `*.min.js`, files over 2 MB and build folders (`dist`, `build`, `target`, `.next`, `node_modules`) are skipped. |
| **Three languages** | Python, JavaScript/TypeScript and Java. Kotlin files aren't scanned (their Gradle manifests are read). Go, C#, Ruby and others aren't supported yet. |

## Checking and fixing

| Limitation | Consequence |
|---|---|
| **Versions need a lockfile or an exact pin** | `check` reads the version from a lockfile or `==1.2.3`-style pin. A range such as `openai>=1.0` doesn't say which version runs, so the finding doesn't claim one. API versions (Stripe, Google Ads) aren't tracked yet. |
| **Model IDs in code strings and settings files** | IDs built at runtime, or kept in JSON, aren't found. In Python, an ID in a comment or docstring is skipped; in JavaScript, TypeScript and Java comments it is still reported. |
| **One schedule per model ID** | A model ID is matched to its maker's API. Azure OpenAI deployments, and the same open model on another host, retire on their own dates. |
| **`-latest` aliases are skipped** | Mistral's `-latest` aliases move to newer models, so only fixed IDs are reported. Cohere's bare `command` ID is skipped too, because the word is common in code. |
| **SDK calls are linked to spec operations by name** | `client.chat.completions.create` is linked to `POST /chat/completions` because the names match, as they do in generated SDKs (OpenAI, Anthropic, Stripe and most others). A method whose name differs from its path, such as `images.generate` for `/images/generations`, isn't linked; `--code` says how many calls it linked. |
| **Request fields are read from literals** | `create(model=..., functions=[...])`, `json={...}` and `JSON.stringify({...})` say which fields a call sends. A request built elsewhere, `**kwargs` or a spread is reported as "may send it". Fields in Java calls aren't read yet. |
| **Eight recipes** | `migrate` fixes OpenAI 0.x to 1.x (Python) and v3 to the current client (Node), retired model IDs in any language, LangChain 1.0 imports, Pinecone v3, Slack's file upload, huggingface_hub's repo settings, and AWS SDK for Java 1.x to 2.x for S3. Anything a recipe can't decide safely is listed under "To check by hand". Other deprecations are reported, not fixed. |
| **Verification needs tests, and Docker** | `--verify` runs pytest, Jest, Vitest, Mocha, `node --test`, Maven or Gradle tests in Docker. `--sandbox local` runs them on this machine instead, where they can reach the network; on Windows it needs WSL or Git Bash. A change is only as checked as the tests that run it: a test that mocks the API with a plain dict can pass even when real 1.x responses wouldn't, which is what `--mock` is for (Python projects only). |
| **Fix it changes versions, not your code around them** | An upgrade without a recipe changes the manifest and the lockfile. If the new version needs other code, your tests or your own reading have to show it. |
| **Fix it can't move everything** | A package that another one holds at an old version stays, and the page names the one to move first. `Pipfile.lock`, `pdm.lock` and files that pip-compile writes come as a command to run. Private registries that need a login don't work in the container. |
| **Fix it doesn't use AI** | It uses recipes and version changes only. AI fixes stay in the terminal, off until you give your own key, with a spending limit. |
| **AI fixes are narrow on purpose** | One function per file per run, Python only, never for model retirements (choosing the next model is yours), and only kept when passing tests ran the change |
| **The knowledge base is curated** | 153 entries from 19 providers, each checked by hand. A provider notice that isn't in it isn't reported; `--kb` adds your own. |

## Security problems

| Limitation | Consequence |
|---|---|
| **An exact version is needed** | A package without one, in a lockfile or a manifest, isn't checked. The dashboard says how many there are. Maven has no lockfile, so for a `pom.xml` only the versions written in it are checked, not what those packages bring in. |
| **"Used" isn't "in danger"** | Deprecify says which files import a package. The public data names the weak function for almost no entry (6 of 14,526 for Python), so it can't say whether your code reaches it. |
| **"No break found" isn't "safe"** | It rests on the version number and on the removals Deprecify knows. Packages do break things in small releases. |
| **Some entries have no rating** | An entry that only has a CVSS 4 score, or none, is shown as "not rated yet" and counts as medium. |
| **Three registries** | PyPI, npm and Maven. Packages from a private registry are matched by name and version, except against harmful packages, where only the name would match. |
| **Python's import names** | The names that packages are imported by come from a list and from the package's own name. For a rare one, "No import found" can be wrong. |

## Your own code

| Limitation | Consequence |
|---|---|
| **Five checks, not a full security review** | They look for keys, database queries, certificate checks and two mistakes in GitHub workflows. Everything else that can be unsafe isn't looked for. |
| **Few and right, rather than many** | A database query is only reported when the text from the user reaches it inside one function. When it passes through another function or file first, it's missed. |
| **Only 21 kinds of key** | Kinds that can be told by their form. A password, or a key of another kind, isn't found. |
| **Only what Git has now** | A key that was taken out of the file, but is still in an old commit, isn't found. In a folder without Git, every file is read but those that are made to hold keys, such as `.env`. |
| **Tests are left out** | Except for a key that is real for certain. |
| **It can't fix these for you** | A key has to be changed where it was made. The page says what to do for each. |

## Packages and licences

| Limitation | Consequence |
|---|---|
| **A guide, not legal advice** | A licence is matched to what it usually asks. How you use a package can change the answer, so ask a lawyer when it matters. |
| **The licence is what the package says** | It comes from the package's page or its licence file. Code that was copied into a package under other terms isn't seen. Without either, the licence is *Unknown*. |
| **The guess about who uses your app** | Until you answer the question on the Licences page, the answer is for a website. |
| **"Never used" is about names** | A package that is loaded by a name built at runtime can look unused. In 30 open-source projects all 76 such answers were right, and your tests check the change. |
| **Comparing versions looks at names** | It sees that a name is gone. It doesn't see that a function wants other arguments or gives something else back. Packages that load their names at runtime get *We can't tell*. |
| **Private packages** | A package is skipped when your files say that it comes from a private registry, Git or a folder. A private name that no file marks as private is asked for on the public registry, as your package manager would. |
| **The first look-up takes longer** | About 20 seconds for 2,500 packages. After that the answers are on your computer. |

## The website's reports

| Limitation | Consequence |
|---|---|
| **A score isn't a grade** | It measures upkeep on one day. A project may keep old models or old examples on purpose. |
| **Only what is public already** | Reports on other people's projects leave out keys, weaknesses in their own code, and what their licences mean for them. |
| **The example is made up** | Its code is. Its packages, their problems, the dates and the recorded fixes are real, from the day the report was made. |

## Not run for real yet

- **The Action with `audit: true`** is tested with a stand-in for GitHub, and hasn't run in a real pull
  request yet.
- **MCP setup** is tested in Claude Code. Codex, Cursor and Antigravity read the same server,
  and their setup follows each client's documented format, but it hasn't been run in them yet.
