<div align="center">
  <img src="uaireg/panel/mark.svg" width="68" height="68" alt="UAIREG">
  <h1>UAIREG</h1>
  <p><strong>Universal AI Provider &amp; Model Registry</strong></p>
  <p>Discover models, verify what each account can run, and give every application its own access key.</p>

  <a href="CHANGELOG.md"><img alt="Version 0.4.1" src="https://img.shields.io/badge/version-0.4.1-087b65"></a>
  <a href="pyproject.toml"><img alt="Python 3.11 or newer" src="https://img.shields.io/badge/Python-3.11%2B-356e9f?logo=python&amp;logoColor=white"></a>
  <a href="contracts/v1/runtime.openapi.json"><img alt="REST API v1" src="https://img.shields.io/badge/REST_API-v1-0f766e"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-6146b6"></a>
  <a href="https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry/actions/workflows/ci.yml"><img alt="Continuous integration" src="https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry/actions/workflows/ci.yml/badge.svg?branch=main"></a>

  <p>
    <a href="#quick-start">Quick start</a> ·
    <a href="#run-as-a-unified-platform">Unified platform</a> ·
    <a href="#integrate-your-application">Integration guide</a> ·
    <a href="#documentation">Documentation</a> ·
    <a href="README.ar.md">Arabic guide</a>
  </p>
</div>

UAIREG is a self-hosted registry and API gateway for teams using more than one AI provider. An administrator manages provider accounts, verifies individual model operations and assigns access. Application backends call one API without receiving the providers' keys.

**A model can be listed and reachable but still reject a request.** The registry tracks connection status, operation usability and activation separately. In this simulation, all four targets are reachable. Only two can run.

![Model registry showing four reachable models, two usable operations, one denial and one exhausted quota](docs/images/registry-en.png)

## 📦 Release overview

| Version 0.4.1 | Included |
| --- | --- |
| **Interfaces** | Python library, CLI, web panel, REST API v1 and an OpenAI-compatible subset |
| **Catalog snapshot** | 334 provider entries and 10,390 provider/model listings, including models offered by multiple providers |
| **Connector coverage** | 22 configured paths, 276 compatible candidates requiring owner approval, 36 reference-only entries |
| **Organization** | 38 built-in group views, plus company, provider, account, custom and personal groups |
| **Integration Center** | 32 downloadable kits, eight code example formats, local Swagger UI and Postman collection |
| **Storage** | SQLite by default or a JSON file store, with separate local profiles |
| **Languages** | English by default; Arabic with right-to-left layout |
| **License** | [MIT](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) |

These are **bundled catalog counts**, not a claim that every service was tested live. [Provider coverage](docs/providers.md) explains which operations each adapter implements.

**New in 0.4.1:** Owners can [edit, reconfirm or restore an approved base URL](docs/catalog.md). Existing accounts stay on their original destination until explicitly moved with a replacement key. [View the change log →](CHANGELOG.md)

## Quick start

### 1. Install from source

You need Git, Python **3.11+** and [uv](https://docs.astral.sh/uv/). Node.js is not required to run the bundled web panel.

```sh
git clone https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry.git
cd Universal-AI-Provider-Model-Registry
uv sync --locked --extra server --no-install-project
uv run --no-sync python -m uaireg --version
```

Run the commands below from the repository root. They use the local checkout and its locked environment.

### 2. Try it without an API key

```sh
uv run --no-sync python -m uaireg demo --panel --port 8790
```

Open [the demo](http://127.0.0.1:8790/) and select **Model registry**. The `portal` application has a default chat model and an embeddings model. Try switching languages, opening a group or inspecting a blocked model.

The demo uses a temporary profile and a mock provider. Do not enter real keys. **Ctrl+C** stops it and discards its data. For the same scenario without a browser, run `uv run --no-sync python -m uaireg demo`.

## Run as a unified platform

One profile stores the accounts, model checks, application grants and spending rules. You can run everything in one process or separate the user-facing runtime from the administration panel.

| Mode | Start | Local address |
| --- | --- | --- |
| 🧪 Temporary simulation | `demo --panel --port 8790` | [Demo](http://127.0.0.1:8790/) |
| 🛠️ Persistent panel **and** API | [Start-UAIREG.cmd](Start-UAIREG.cmd) or the first command below | [Dashboard](http://127.0.0.1:8788/) · [Admin API](http://127.0.0.1:8788/docs) |
| 🔌 Runtime-only API | [Start-Gateway.cmd](Start-Gateway.cmd) or the second command below | [Runtime API](http://127.0.0.1:8787/docs) |

**Terminal 1 — create or reopen the persistent workspace:**

```sh
uv run --no-sync python -m uaireg panel --profile workspace --port 8788
```

Choose a temporary admin password of 12–256 characters, then sign in at [127.0.0.1:8788](http://127.0.0.1:8788/). The password lasts for this session. The profile persists. The panel also accepts application keys on its runtime routes, so it is sufficient for a single-process setup.

**Terminal 2 — optionally separate the runtime:**

```sh
uv run --no-sync python -m uaireg gateway --profile workspace --port 8787
```

Use the **same OS account, profile and storage location** in both terminals. The gateway serves runtime routes and documentation without administration endpoints. It can remain running after you close the panel.

```mermaid
flowchart LR
    Admin["Administrator"] --> Panel["Panel :8788"]
    Panel --> Store[("Workspace")]
    App["Your backend"] -->|Application key| API["Runtime API :8787"]
    API -->|Check grants and limits| Store
    API -->|Approved target only| Provider["AI provider"]
    User["Browser or mobile app"] -->|Host session| App
```

> **Deployment:** Both launchers bind to loopback. For another machine, put the runtime behind an authenticated HTTPS boundary with trusted host settings. Keep the admin panel and demo private. Windows can use current-user DPAPI; other hosts need a supported secure keyring or a separately managed master key. Review [installation, storage and recovery](docs/operations.md) before storing real credentials.

### Activate a model

1. **Provider catalog:** find a provider. If prompted, verify the HTTPS base URL against its official documentation before approving it.
2. **Connections:** add the provider key and fetch the models available to that account. Public listings alone do not grant access.
3. **Model registry:** select one target and run **Check connection** and **Test usability** for the operation you need. Review the estimate before authorizing a potentially billable probe.
4. **Integration center → Applications:** register an app, for example `portal`. Choose its channels, permitted targets or groups, request limits and daily budget.
5. **Model activation:** use the same app ID. Enable **Chat** for text chat or **System** for embeddings, select a default with the star, then **Save activation**.
6. **Runtime pricing:** set an estimate for the account and operation, a minute ceiling and an output limit. A one-time probe approval does not fund ongoing use. A zero budget blocks positive-cost calls.
7. **API keys:** issue an application key, save it in your backend's secret manager and try **Test integration → List models** before sending a generation request.

A target must be **both permitted and effectively activated** for the app and channel. UAIREG does not silently switch to another provider if the selected target fails.

<details>
<summary>View the Integration Center with a simulated application</summary>

![Integration Center showing application grants, usage and key management](docs/images/platform-en.png)

</details>

## Integrate your application

### Choose a connection method

| If your system uses… | Start with… |
| --- | --- |
| Any HTTP client, Postman or an API generator | [REST kit](uaireg/kits/rest.zip) · [Runtime OpenAPI](contracts/v1/runtime.openapi.json) |
| An existing OpenAI client | [Compatibility wrapper](uaireg/kits/openai.zip) · [Supported operations](#openai-compatible-clients) |
| Python, PHP, TypeScript, Java or .NET | [SDK source and build instructions](sdk/README.md) |
| Django, FastAPI, Flask, Laravel, Symfony, Express, NestJS, Next.js, Spring Boot or ASP.NET Core | [Framework adapters](sdk/bridges/) |
| WordPress, Moodle, OJS, Odoo, ERPNext or Oracle APEX | [Platform-specific kits](uaireg/kits/) · [Installation notes](docs/integration-center.md) |
| Android, iOS, Flutter, React Native or a browser | [Mobile examples](examples/mobile/) · [Browser helper](examples/web/browser.js) using your authenticated backend |

In **Integration center → SDK library**, search by language or system and download a ZIP. Each kit contains its own README. The collection includes libraries, adapters, host examples and an API contract, not 32 independently certified products. See the [download index and checksums](uaireg/kits/index.json).

### Configure your backend

| Environment variable | Example or source |
| --- | --- |
| `UAIREG_URL` | `http://127.0.0.1:8787` for the gateway, or `http://127.0.0.1:8788` for a single process. No trailing slash or `/v1`. |
| `UAIREG_APP_ID` | `portal`, matching the application and activation |
| `UAIREG_API_KEY` | The **application key** from Integration Center. Never the admin password or a provider key. |

See [the configuration example](.env.example). Inject these variables into the server process; the file is not loaded automatically. Never embed a gateway credential in frontend code. Authenticate your users and authorize their operations in your own backend.

### REST API

The first call reads the registry without sending a request to the provider. These examples use a POSIX shell with the variables above already set.

```sh
curl --fail-with-body --get "$UAIREG_URL/v1/runtime/models" \
  --header "Authorization: Bearer $UAIREG_API_KEY" \
  --data-urlencode "app=$UAIREG_APP_ID" \
  --data-urlencode "channel=chat"
```

To send a **potentially billable** request to the default chat model:

```sh
curl --fail-with-body "$UAIREG_URL/v1/runtime/chat" \
  --header "Authorization: Bearer $UAIREG_API_KEY" \
  --header "Content-Type: application/json" \
  --data "{\"app\":\"$UAIREG_APP_ID\",\"channel\":\"chat\",\"operation\":\"chat\",\"text\":\"Hello\"}"
```

A mock response looks like this. Target and trace IDs vary.

```json
{
  "target_id": "t_example",
  "operation": "chat",
  "output": "Mock: Hello",
  "trace_id": "tr_example"
}
```

If you have not selected a default, include a `target_id` from the first response. For embeddings, use `POST /v1/runtime/invoke` with `channel: "system"` and `operation: "embeddings"`. The [integration guide](docs/integration-center.md) includes PowerShell examples and a Postman walkthrough.

### Python

From the checkout, use `uv run --no-sync python`. In a separate backend environment, install the package from your local clone with `python -m pip install /path/to/Universal-AI-Provider-Model-Registry`.

```python
import os
from uaireg.sdk import Client

client = Client(os.environ["UAIREG_URL"], os.environ["UAIREG_API_KEY"])
app = os.environ["UAIREG_APP_ID"]
for model in client.models(app, "chat"):
    print(model["target_id"], model["model"], model["default"])
```

For a trusted application that owns its registry and does not need HTTP, see the [embedded Python example](examples/python/local.py). Use the same storage engine and profile directory when sharing a CLI-managed registry.

### OpenAI-compatible clients

Point the client to `UAIREG_URL + "/v1"` and supply the **application key**. Use an ID from `GET /v1/models` or `default` for a starred target. The key identifies the app.

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url=os.environ["UAIREG_URL"] + "/v1",
    api_key=os.environ["UAIREG_API_KEY"],
    max_retries=0,
)
print([model.id for model in client.models.list().data])
```

This example requires the separate `openai` Python package. Compatibility covers model listing and retrieval, text-only `/v1/chat/completions` and single-input `/v1/embeddings`. SSE is buffered until the provider response is validated. The Responses API, tool calls, image messages and native token streaming are not implemented.

## 🧭 Troubleshooting

| Symptom | What to check |
| --- | --- |
| Connected but activation is unavailable | Check the **operation's** usability, not only reachability. Review any skipped test or expired result. |
| Empty list or `NO_ACTIVE_MODEL` | Check the app ID, allowed groups, channel, current activation and default target. |
| HTTP 401 / 403 | Verify the app key, expiry, pause state and permissions. Do not substitute an admin token. |
| HTTP 429 | Review daily quota, minute limits, price estimate and budget. Reserved costs are estimates, not invoices. |
| The provider changed its URL | Edit the approved default, then move each affected account explicitly. Recheck pricing and activation. |

## 🧪 Development and verification

```sh
uv run --no-sync python -m tools.verify
uv run --no-sync python -m tools.scan
```

The full profile also exercises SDKs and Chrome over local HTTP. Install the [required toolchains](docs/verification.md), then run:

```sh
npm ci --ignore-scripts
uv run --no-sync python -m tools.verify --full
```

Tests use isolated profiles and synthetic provider responses. They verify registry behavior, not your account's live access, price or quota. See [contributing](CONTRIBUTING.md), [support](SUPPORT.md) and [private security reporting](SECURITY.md).

## Documentation

| Area | References |
| --- | --- |
| Operations | [Installation and recovery](docs/operations.md) · [CLI](docs/cli.md) · [Security review](docs/security-review.md) |
| Providers | [Catalog](docs/catalog.md) · [Adapter authoring](docs/providers.md) · [Smart groups](docs/groups.md) |
| Integration | [Integration Center](docs/integration-center.md) · [REST reference](docs/api.md) · [SDK matrix](docs/integrations.md) |
| Engineering | [Architecture](docs/architecture.md) · [Contracts](contracts/v1/) · [Examples](examples/) · [Verification](docs/verification.md) |
| Localization | [Arabic operations guide](docs/guide.ar.md) · [Arabic integration guide](docs/integration-center.ar.md) |

## Author and license

Created and maintained by **[Saddam Al-Slfi](https://github.com/saddamalsalfi)** · [@saddamalsalfi](https://github.com/saddamalsalfi) · [Author profile](AUTHORS.md) · [How to cite](CITATION.cff)

Copyright © 2026 Saddam Al-Slfi. UAIREG is distributed under the [MIT License](LICENSE). The bundled catalog and Swagger UI retain their [respective notices](THIRD_PARTY_NOTICES.md).
