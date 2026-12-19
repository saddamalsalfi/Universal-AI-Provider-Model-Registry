# Verification and traceability

## Release 0.4.1

The GitHub distribution was tested from a clean checkout without the local design inputs, virtual environment, build outputs or private workspace. A locked server install and the CLI demo returned `Mock: Hello`. The [distribution checks](../tests/test_distribution.py) verify public links, package metadata, the checkout storage boundary and temporary demo cleanup. On Unix, the demo test also runs through a symlink to simulate a system temp alias. Every downloadable kit includes the project license. The README's cURL, Python SDK and OpenAI examples were run against an isolated local gateway.

~~~text
PASS: 82 tests | SQLite + JSON | CLI + Python + REST
PASS: 85 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
~~~

The larger suite includes all core tests. [GitHub Actions](https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry/actions/workflows/ci.yml) runs the core suite on Windows, macOS and Ubuntu. Ubuntu also runs the full suite, including compiled clients and browser tests. On managed workstations, application control may prevent locally built .NET assemblies from running. Use a development environment approved for building and testing these clients.

[Endpoint tests](../tests/test_endpoint.py) cover matching and mismatched confirmations, fixed definitions, owner and simulator gates, optional destination lists, stale updates, account isolation, credential replacement, rollback of failed writes, retained target IDs and reset of evidence and pricing on SQLite and file storage. [Chrome](../tests/endpoint.mjs) exercises the approved ClinePass scenario with a disabled test account, both languages, restoration, a narrow viewport and distinction between rotating a key and moving an account. No live account or external inference is involved.

## Release 0.4.0 · 2026-12-19 UTC

[Application tests](../tests/test_integrations.py) exercise key persistence, expiry, rotation, revocation and pause, intersecting grants, linked groups, backups, daily and minute limits, price configuration, native and compatible requests, the runtime-only schema, hashes and ZIP integrity. [Browser tests](../tests/integrations.mjs) drive registration, key issuance, consent, local generation, REST examples, usage, downloads and Swagger in Chrome, including RTL/LTR and a narrow viewport. On Windows the full run needs PowerShell and Node in addition to the tools listed below.

~~~text
PASS: 77 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
~~~

The installed wheel also passed the vault, restart, migration and runtime gateway checks on the file profile. Reproduce with `python -m tools.smoke`. Optionally install `openai==2.54.0` in a separate test environment with the server dependencies and run `python -m tools.bridge_smoke` from the checkout; this uses the temporary local mock endpoint only.

Downloaded Python, PHP, Node and PowerShell clients ran against a local mock-backed Uvicorn gateway. Separate checks ran the unpacked OpenAI wrapper using openai 2.54.0 (models, text completion, embeddings, buffered SSE) and FastAPI router (denied/allowed requests, list, chat). PHP bridge syntax was checked. Java and .NET tests cover the underlying clients, not every framework. The archive checks do not certify deployment of the 32 downloads. No external inference, actual provider keys, cloud accounts or customer profiles were used.

## Release 0.3.0 · 2026-12-19 UTC

[Group tests](../tests/test_groups.py) cover automatic creation on empty and populated stores, connection and activation expiry, multiple accounts per provider, deletion, preservation of legacy manual IDs, price and capability classification, isolated preferences, stale previews, frozen runs, CLI and REST. [Chrome tests](../tests/groups.mjs) cover both languages, a 390px viewport, filtering, favorite and bookmark actions, scoped previews, empty-group behavior, manual groups and drill-down. The [Arabic example](images/groups-ar.png) uses demo accounts, not a customer workspace.

~~~text
PASS: 67 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
Wheel + vault + restart + migration: PASS
PASS: no matching secret patterns
Panel: PASS
~~~

## Release 0.2.1 · 2026-12-19 UTC

The [Gemini regression](../tests/test_probe.py) reproduced a reachable model with no price policy, a skipped usability check and a disabled switch. In temporary SQLite and file profiles a confirmed probe sent exactly one mocked generateContent request, then allowed the user to save Chat. The [Chrome test](../tests/probe.mjs) exercised the Arabic flow, mobile dialog width, unchecked confirmation, estimate edits, save and re-login. Additional cases cover stale approvals, positive owner ceilings, idempotency, denied usage, malformed or thinking-only replies and non-owner access. No vendor credentials, customer data or paid inference were used in these tests.

~~~text
PASS: 61 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
Wheel + vault + restart + migration: PASS
Panel: PASS
~~~

## Release 0.2.0 · 2026-12-18 UTC

On the same Windows checkout, `python -m tools.verify --full` returned exit 0:

~~~text
PASS: 55 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
~~~

- [Catalog tests](../tests/test_catalog.py) walk every provider/model pair before any account is configured, verify metadata joins on both stores, exercise exact endpoint approval, partial update rejection, role separation, demo isolation, local login throttling and CLI initialization. The [Chrome scenario](../tests/catalog.mjs) covers English, Arabic, phone layout, cross-provider search, an isolated credential, listing and disabled import. Network calls for this account use a simulated OpenAI response.
- A separate public fetch from [Models.dev](https://models.dev/api.json?type=all) contained 332 providers and 10,390 entries. Re-normalization matched the shipped snapshot. [Directory coverage](catalog.md) distinguishes templates from reviewed candidates and information-only records. No provider account, entitlement, live inference or price was verified.
- Repeated background checks exposed a Windows lock-file race. [Regression coverage](../tests/test_paths.py) simulates release during inspection and rejects a hard-linked file. The full browser matrix then passed for both storage engines.
- The earlier 0.1.0 observations below are retained for traceability. The oldest client's package version is independent from the Python host version.

## Previous release

**Release 0.1.0 · 2026-12-18 UTC.** Local Windows 11 x64 10.0.26340. Source checkout tested with Python 3.14.6, SQLite 3.53.1, Pydantic 2.14.4, FastAPI 0.168.3, HTTPX 0.29.0, cryptography 50.0.2 and filelock 4.6.2. Other installed local Python 3.14.11 also ran the two-engine campus scenario. Build tools: uv 0.11.21, TypeScript 5.9.3, Node 22.20.0, PHP 8.4.13, Java 21.0.7, .NET SDK 10.0.302, Chrome 159.0.8154.59 via playwright-core 1.66.1.

## Reproduce

After the locked install, use the environment's Python from the checkout. Core-only testing requires no external provider connectivity. The full profile also requires installed runtimes and local build tools:

~~~sh
python -m tools.verify
npm ci --ignore-scripts
python -m tools.verify --full
node tests/panel.mjs
python -m tools.scan
ruff check uaireg tests tools examples/python
python -m pip_audit --local --skip-editable --progress-spinner off
npm audit --audit-level=high
~~~

Historical 0.1.0 full result, exit 0:

~~~text
PASS: 46 tests | SQLite + JSON | CLI + Python + REST + PHP + TypeScript + JVM + .NET + Chrome
~~~

Counts refer to test methods, not the number of subcases. The normal profile uses the same suite without external SDK builds/browser subcases. T16 in full mode compiles clients and runs PHP, Node, Java, .NET and a local browser against the exact restarted CLI store. The standalone panel test also exercises save, reload and credential schema rendering. Both desktop directions and a 390-pixel viewport were inspected. No independent WCAG audit. The schema tests exercise catalog shape, scope oneOf, fixtures, role boundaries, NDJSON, portable recovery and signed updates. [CLI and SDK tests](../tests/test_interfaces.py), [acceptance](../tests/test_acceptance.py), [campus](../tests/test_campus.py), [contract tests](../tests/test_contracts.py), [browser](../tests/panel.mjs).

| ID | Evidence on SQLite and file |
|---|---|
| T01 | Same native ID isolated; only the valid account receives activation |
| T02 | Duplicate and third-page failure preserve previous targets and eligibility |
| T03 | Metadata success with denied use cannot enable |
| T04 | Manual target inference supersedes denied metadata, retains history |
| T05 | 4 scopes × 3 modes × CLI/direct Python/REST; full profile adds browser dispatch and frozen target lists |
| T06 | Empty group/selection, extra scope fields and foreign IDs fail before send |
| T07 | Numeric embeddings, text, pending video, embedded error, invalid stream/shape |
| T08 | Quota vs rate vs timeout, unknown price and tighter owner ceiling |
| T09 | Reopen without inference and recover active selections |
| T10 | Rotate inside an in-flight callback, reject stale result, idempotency collision and replay |
| T11 | Wrong channel, disabled ID and incompatible both-channel approval rejected |
| T12 | Racing default revisions; interrupted atomic replacement preserves previous JSON |
| T13 | Cancel in a request, resume without repetition, retry failed targets only |
| T14 | Synthetic credential canary absent from stored files, reports and errors; wrong master and changed external reference blocked |
| T15 | Destination restrictions, redirect handling, runtime-only principal and cross-workspace isolation |
| T16 | CLI configuration → reopened server → SDKs/panel, rotate, recheck, reapprove, disable |
| T17 | Simulated expiry and removal of default after restart |
| T18 | Round-trip migration and forced replacement fault without source loss |

**Build observations.** Windows application control blocked a temporary isolated build interpreter and the newly generated console launcher. Using the existing virtual-environment interpreter, a local build backend, and python -m uaireg worked without changing host policy. A Starlette warning concerns the older TestClient HTTPX adapter; real loopback tests also run. Initial dependency scans identified findings for cryptography 49 and filelock 3. The manifest and lock were raised to 50.0.2 and 4.6.2; subsequent local dependency checks found no known vulnerabilities in the tested environment. npm audit reported zero. The local secret-pattern scan passed. After installation into a temporary target with uv, `python -m tools.smoke` verified all five archives and the installed wheel through independent CLI processes using Windows DPAPI, SQLite → file migration, and a second authorized invocation. The wheel is intended for installation, not direct ZIP imports. The PHP client manifest now identifies the project license as MIT.

## Live and deferred work

No external inference or paid account was used. [Provider matrix](providers.md). Optional live check is outside the suite: provision disposable test credentials via UAIREG_SECRET_LIVE, set UAIREG_LIVE_PROVIDER, UAIREG_LIVE_MODEL, UAIREG_LIVE_ESTIMATE, UAIREG_LIVE_USD (positive estimated price ≤ cap ≤ 1), and explicitly set UAIREG_LIVE_APPROVAL to ONE_TEST_REQUEST. Then run `python -m tools.live` only under an approved vendor spending cap. This is not an invoice guarantee.

Not verified: real provider accounts, ADC/SigV4 cloud sessions, a second recovery device, external TLS, production-scale failure/load testing, mobile toolchains, Oracle or host CMS deployments. V1 supports tested text chat and embeddings protocol paths, mock feature validators, and buffered REST streaming. Provider-native streaming, automated polling of generative media jobs, executable multimedia/tool probes for all cloud providers, distributed concurrency/quotas, full chat UI, native mobile distributions, real price feeds and turnkey CMS plugins are not delivered. A metadata field or HTTP example is not implementation of those features.
