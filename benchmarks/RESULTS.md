# How accurate is Deprecify?

Every number here was measured on public code, in December 2026, with version 2.

| What was checked | Right |
|---|---|
| [A use of an API that the scanner found](#finding-each-use-of-an-api) | **337 of 340 (99.1%)** |
| [An API shutdown that reaches the code](#api-shutdowns-in-57-projects) | 39 of 40 |
| [Known security problems, against OSV.dev's own answers](#known-security-problems) | 5,459 of 5,460 packages |
| [A database query built from what a user sends](#the-checks-on-your-own-code) | 210 of 212 (99%) |
| [A certificate check that is off](#the-checks-on-your-own-code) | 231 of 241 (96%) |
| [A workflow that runs text from anybody](#the-checks-on-your-own-code) | 11 of 11 |
| [A package that is never used](#the-checks-on-your-own-code) | 76 of 76 |
| [What a licence is](#the-checks-on-your-own-code) | 198 of 200 |

Most of the wrong ones led to a fix, so today's numbers are a little better.

The rows were read by an AI assistant (Claude) working with the maintainer, each one in its file.
Samples are small, so the real number can be a little higher or lower. If you find a wrong verdict,
please [tell us](https://github.com/Deprecify-Labs/deprecify/issues).

## The projects

57 open-source repositories, each at one exact commit ([`corpus.toml`](corpus.toml)). 17 are mainly
Python, 25 mainly JavaScript or TypeScript, and 15 mainly Java. The [full list](#each-project) is
below.

| | Python | JavaScript, TypeScript | Java | All |
|---|---|---|---|---|
| Source files | 9,063 | 12,295 | 2,442 | **23,800** |
| Uses of an API | 16,950 | 8,613 | 20,997 | **46,560** |

Eight files couldn't be read. Four are Home Assistant's, and need Python 3.14: Deprecify reads Python
with the version that it runs on. The other four aren't valid Python.

## Finding each use of an API

Everything else starts here: which lines of your code use which API.

| | Python | JavaScript, TypeScript | Java | All |
|---|---|---|---|---|
| **When it says "here is a use", is it right?** | 99 of 100 | 119 of 120 | 119 of 120 | **337 of 340 = 99.1%** (likely 97.4 to 99.7) |
| **Does it find each file that imports an SDK?** | yes | yes | yes | yes, if the file can be read |
| **How many of the uses does it find?** (an estimate) | 93% (likely 90 to 96) | 97% (likely 95 to 99) | 97% (likely 96 to 98) | |

"Likely" is the 95% range.

### What counts as a use

A place where your code depends on what an SDK offers:

- a call or a constructor: `client.chat.completions.create(...)`, `new Stripe(key)`
- a class, constant, exception or type of the SDK: `ChatModel.GPT_4O`, `except stripe.error.CardError`,
  `x: genai.types.Part`
- a request to the URL of a known API
- an import of the SDK, which is counted apart

These don't count: a field of an answer (`response.choices[0].message`), and what every object of the
language can do, such as Java's `toString()` or JavaScript's `error.name`.

### How it was measured

1. **Is it right?** Uses were picked at random, at most 15 from each project, and each was read next to
   its line: [all 340](review/uses.csv). Two of the three wrong ones are still found today: a list with
   the type of an SDK, where `messages.append(...)` looks like a call to the SDK, and a field that is
   written on a typed request.
2. **Does it find the imports?** A plain search for import lines, which shares no code with the scanner,
   finds SDKs in 6,229 files. The two disagree on [41 of them](review/imports.csv), and each time the
   scanner is right or can't read the file: 20 imports are only in a comment, 5 are inside a string, 13
   are a project's own classes, and 3 files aren't valid Python.
3. **What does it miss?** 16,636 lines look like a call to an SDK, but the scanner passed them over. Of
   these, 350 were picked at random, in the first 38 projects of the list, and read:
   [the sheet](review/passed_over.csv). 50 are uses that it misses today, and the estimate above comes from
   them. Six whole files were read too, for uses on lines that don't look like one: it found 31 of 32.

Reading the lines found mistakes in the scanner. Each was fixed and has a test. Then a new sample was
drawn, so that no fix was judged on the lines that led to it. Some of them:

- JavaScript's own methods on an SDK's data, such as `choices.map(...)`, counted as uses of the SDK.
- A Java value with a type of its own (`String s = sdk.call()`) was followed as if it were the SDK's.
- A project's own classes, inside the namespace of an SDK, were taken for the SDK.
- What another file exports (`import { client } from "./openai"`) wasn't followed.
- What a Java lambda is given, as in `matches.forEach(m -> m.score())`, wasn't followed.

### What it still misses

The 50 lines, by cause:

| Cause | Lines | For example |
|---|---|---|
| Java lambdas and streams | 14 | `response.getItem()`, where `response` comes from a call that it can't follow |
| A client that is made or kept somewhere else | 13 | `getStripe().webhooks.constructEvent(...)`, `S3ClientFactory.s3Client.deleteBucket(...)` |
| Java classes without an import of their own | 8 | Azure's samples, which live inside `com.azure.cosmos` |
| Python parameters without a type | 6 | `container.delete_item(...)`, where `container` is a parameter |
| Java types that it can't work out | 5 | `replicationConfig.rules().get(0)` |
| An import that is made while the program runs | 3 | `genai = pytest.importorskip("google.genai")` |
| A loop over what an SDK returned | 1 | `bucket.deleteFiles(...)`, for each bucket of a list |

It skips these rather than guess. More in the [limitations](../docs/LIMITATIONS.md).

## API shutdowns in 57 projects

What `deprecify check` finds in the same projects, as of 25 December 2026, with 153 known deprecations:

| | |
|---|---|
| Projects with at least one | 33 of 57 |
| Shutdowns, each counted once for a project | 570: 454 are past, 49 come within 30 days, 30 within 90 days, 29 later, and 8 have no date |
| Places in the code | 13,992, and 12,111 of them are model IDs |

AI models are most of it. GPT-4o and GPT-4.1, which stop on 14 January 2027, are in 23 projects. The models
that stopped on 23 October 2026 are in 22, and GPT-5, which stopped on 11 December, is in 16. About three of
four places are in tests, which is why `--exclude tests` exists.

**Is it right?** 40 places were picked at random and read: [the sheet](review/shutdowns.csv). 39 are a
retired model or API that is really used. The other was a model ID in a docstring, and version 2 leaves it
out. Three of the 39 are settings for Azure OpenAI, where Azure has its own dates: the model is right, and
the date may not be.

## Known security problems

[`security.py`](security.py) asks OSV.dev about the same packages and versions, and compares the answers.
The nightly list is made from OSV.dev's data, so this looks for mistakes in how Deprecify reads versions,
and in how the list is made.

| What was asked | Packages | Same answer |
|---|---|---|
| Packages with a known problem, picked at random, at a version on the edge of it (200 each for PyPI, npm and Maven) | 600 | **600** |
| Every locked package of Saleor, Cal.com, Apache Druid and MLflow | 4,860 | **4,859** |

The one that differs does so on purpose. Cal.com's lockfile has `http 0.0.1-security`, the empty version
that npm puts in place of a harmful package it removed. OSV.dev calls every version of `http` harmful, and
Deprecify leaves npm's placeholder out.

## The checks on your own code

A check ships only when at least 95 of 100 of its answers are right. To measure that, files were found with
GitHub's code search in public projects, the check was run on them, and one finding for each project was
read.

| Check | Python | JavaScript, TypeScript | Java | All |
|---|---|---|---|---|
| **A database query built from what a user sends** | 63 of 64 | 90 of 90 | 57 of 58 | **210 of 212 = 99%** |
| **A certificate check that is off** | 123 of 127 | 61 of 64 | 47 of 50 | **231 of 241 = 96%** |

| Check | Right |
|---|---|
| **A workflow that runs text from anybody** (180 workflow files, 11 projects with a finding) | **11 of 11** |
| **A package that is never used** (30 projects, their whole code) | **76 of 76** |
| **What a licence is** (200 packages, against the package's own page or licence file) | **198 of 200**, both fixed |

- These numbers are from before the fixes that they led to. One of the wrong queries was checked against a
  list first. Most of the wrong certificate findings were a setting that somebody chooses, or a line that is
  already marked with `# nosec`. All of these are left out now. In Java, that check was below 95 of 100
  until then.
- One certificate finding in Python and one in JavaScript could be read either way. They count as wrong.
- The search looks for words such as `verify=False`. So this says how often a finding is right, not how many
  are missed. The [limitations](../docs/LIMITATIONS.md#your-own-code) say what is missed on purpose.
- Which projects these are isn't listed, because each finding is a weakness in somebody's code.
- Secret keys were tried on the 57 projects. Everything that the filter calls a placeholder is one, and the
  one key that it reports outside tests is real. That is too few to give a percentage.

## Fixes and changes between two versions of an API

- **A real move.** [`migrate_real.py`](migrate_real.py) takes scrapeghost at its last commit on openai 0.x,
  and lets `deprecify migrate` move it to 1.x. Nothing is edited by hand, and all 37 of its own tests pass
  before and after.
- **Real changes.** [`openapi_history.py`](openapi_history.py) runs `deprecify diff` on four changes that
  OpenAI made to its published description of the API. It finds what OpenAI says happened.
- **The right calls.** [`spec_links.py`](spec_links.py) links calls in four of the projects to the
  operations of OpenAI's and Stripe's APIs, and checks calls that must not be linked too.

## Speed

`deprecify audit --offline`, on an Apple M1 laptop, one project after the other, with the security list
already there:

| | |
|---|---|
| All 57 projects, 23,800 source files | 279 seconds |
| The middle one | 1.9 seconds |
| The slowest, LibreChat with 5,733 files | 67 seconds |

With the internet, the first audit of a project also asks the registries about its packages: about 20
seconds for 2,500 of them. After that, the answers are on your computer. `deprecify check` alone takes about
100 seconds for all 57.

## Each project

"Couldn't read" are files that aren't valid Python, or that need a newer one.

| Project | Files | APIs | Uses | Couldn't read |
|---|---|---|---|---|
| simonw/llm | 61 | 1 | 59 |  |
| 567-labs/instructor | 686 | 11 | 1,009 |  |
| TheR1D/shell_gpt | 28 | 2 | 8 |  |
| gpt-engineer-org/gpt-engineer | 84 | 5 | 59 |  |
| openai/openai-agents-python | 1,065 | 6 | 2,412 |  |
| yoheinakajima/babyagi | 46 | 3 | 16 | 1 |
| getzep/graphiti | 356 | 7 | 67 |  |
| mem0ai/mem0 | 1,033 | 24 | 566 |  |
| assafelovic/gpt-researcher | 575 | 12 | 160 |  |
| browser-use/browser-use | 76 | 5 | 23 |  |
| pydantic/pydantic-ai | 3,326 | 18 | 6,241 |  |
| Netflix/dispatch | 876 | 6 | 207 |  |
| saleor/saleor (`saleor/payment`) | 139 | 5 | 140 |  |
| mlflow/mlflow (`mlflow/store/artifact`) | 52 | 6 | 27 |  |
| home-assistant/core (6 integrations) | 61 | 16 | 248 | 4 |
| GoogleCloudPlatform/python-docs-samples (Storage, BigQuery, Pub/Sub) | 337 | 4 | 1,079 |  |
| Azure/azure-sdk-for-python (samples) | 133 | 3 | 1,684 |  |
| awsdocs/aws-doc-sdk-examples (S3, DynamoDB) | 483 | 2 | 5,231 |  |
| anthropics/anthropic-quickstarts | 431 | 5 | 338 |  |
| stripe-samples/accept-a-payment | 153 | 1 | 142 |  |
| stripe-samples/subscription-use-cases | 83 | 1 | 251 |  |
| stripe-samples/checkout-one-time-payments | 22 | 1 | 29 |  |
| TwilioDevEd/api-snippets | 2,775 | 1 | 9,337 | 3 |
| mckaywrigley/chatbot-ui | 262 | 9 | 96 |  |
| danny-avila/LibreChat (`api`, `packages`) | 5,733 | 11 | 347 |  |
| Mintplex-Labs/anything-llm (`server`) | 606 | 18 | 702 |  |
| novuhq/novu (providers) | 244 | 12 | 104 |  |
| openai/openai-realtime-console | 13 | 1 | 3 |  |
| openai/openai-node (examples) | 101 | 2 | 303 |  |
| anthropics/anthropic-sdk-typescript (examples) | 37 | 1 | 180 |  |
| GoogleCloudPlatform/nodejs-docs-samples (Functions, Storage, Pub/Sub) | 175 | 6 | 204 |  |
| openai/openai-java (examples) | 66 | 1 | 642 |  |
| anthropics/anthropic-sdk-java (examples) | 54 | 2 | 610 |  |
| langchain4j/langchain4j-examples | 303 | 4 | 1,855 |  |
| GoogleCloudPlatform/java-docs-samples (Storage, BigQuery, Pub/Sub) | 91 | 4 | 494 |  |
| Azure/azure-sdk-for-java (samples) | 84 | 3 | 2,447 |  |
| jenkinsci/github-plugin | 129 | 1 | 141 |  |
| killbill/killbill-stripe-plugin | 31 | 1 | 356 |  |
| lobehub/lobe-chat (`packages/model-runtime`) | 661 | 11 | 396 |  |
| langchain-ai/langchainjs (OpenAI, Anthropic) | 177 | 3 | 1,568 |  |
| calcom/cal.com (Stripe) | 116 | 1 | 44 |  |
| medusajs/medusa (Stripe) | 21 | 1 | 31 |  |
| dubinc/dub (Stripe) | 69 | 3 | 42 |  |
| supabase/supabase (examples) | 73 | 4 | 7 |  |
| n8n-io/n8n (AI nodes) | 368 | 16 | 145 |  |
| vercel/ai (an example) | 1 | 1 | 9 |  |
| vercel/ai-chatbot (`lib/ai`, chat API) | 38 | 1 | 28 |  |
| twentyhq/twenty (billing) | 316 | 5 | 184 |  |
| mendableai/firecrawl (`lib`, `scraper`) | 201 | 1 | 42 |  |
| openai/openai-agents-js (examples, OpenAI) | 462 | 3 | 263 |  |
| Nutlope/llamacoder (`app`, `lib`) | 97 | 2 | 31 |  |
| spring-projects/spring-ai (OpenAI, Bedrock, Anthropic) | 78 | 4 | 2,383 |  |
| apache/camel (AWS, Twilio) | 40 | 2 | 656 |  |
| Azure-Samples/azure-search-openai-demo-java (`app/backend`) | 50 | 4 | 128 |  |
| langchain4j/langchain4j (4 modules) | 139 | 4 | 2,286 |  |
| apache/druid (S3 extension) | 47 | 3 | 218 |  |
| trinodb/trino (S3 file system) | 36 | 1 | 282 |  |

## What these numbers don't say

- About a third of the projects are samples from the providers themselves, which are easier to read than an
  app. LibreChat, AnythingLLM, pydantic-ai, Netflix Dispatch, Saleor and Home Assistant are the better test.
- Of large projects, only the folders that use an API were read. The list names them.
- How many uses it finds is an estimate from 350 lines and six files.
- One reviewer read each line, not two.

## Run it again

```bash
uv run python benchmarks/run.py --workdir ~/deprecify-bench
uv run python benchmarks/review.py --workdir ~/deprecify-bench imports
uv run python benchmarks/review.py --workdir ~/deprecify-bench sample --seed 20261214
uv run python benchmarks/review.py --workdir ~/deprecify-bench candidates
```

`run.py` gets each project at its commit and scans it. For a large one it gets only the folders in the list.
The code is read, never run. `review.py` makes new sheets to fill in, in `~/deprecify-bench/review`.
