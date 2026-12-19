# Integration Center · 0.4.0

[العربية](integration-center.ar.md) · [Runtime OpenAPI](../contracts/v1/runtime.openapi.json) · [REST kit](../uaireg/kits/rest.zip) · [Archive index](../uaireg/kits/index.json) · [Older SDKs](integrations.md)

## Choose a boundary

| Where the caller runs | Interface |
| --- | --- |
| An existing server that can send HTTP | Native REST. Use the REST API tab for a ready-made example. |
| An existing application using Chat Completions | Select the OpenAI compatible tab. Point the SDK base URL to the gateway plus `/v1`. |
| A supported language or server framework | SDK library → search → Download ZIP. Read the specific README inside before installing. |
| A browser or mobile application | Authenticate users to your server. Its access-controlled endpoint calls UAIREG; mobile/browser helpers have no UAIREG secret. |
| Trusted Python service in the registry process | `Registry.application_client(secret)` obtains a scoped handle. The owner registry and its files must never be exposed to tenant code. |

## First connection on Windows

1. Start [Start-UAIREG.cmd](../Start-UAIREG.cmd). Enter a temporary 12–256 character admin password at the prompt. Sign into [the local panel](http://127.0.0.1:8788/). If needed run `uv sync --locked --extra server --no-install-project` in the project root first. Stop an older panel process before restarting the new version.
2. In Connections, add or reuse an account. Discover the model and confirm usability for the operation. The application never needs the provider's key.
3. In **Integration center → Applications → Register app**, choose a stable ID such as `portal`, display name, channels, request limits, daily estimated budget and allowed groups or individual targets. The allowed list is the **union** of these groups and targets. A target must **also** have an effective activation for this app ID and channel. Personal favorite/bookmark groups are excluded. Membership is evaluated on every invocation. Only the owner can edit a linked custom group; unlink it before deletion.
4. Click **Model activation** on the app card. Enable Chat → Chat or System → Embeddings in the registry, set a star for the default, then save. Direct requests can instead specify a target ID. Use the **same** app ID; the panel sets it for you when following the button.
5. For a real connection configure **Runtime pricing**. Use your own conservative estimate per request for that account and operation. A remote estimate must be positive. Also set a per-minute ceiling and maximum output tokens. The estimate and token cap are shared with checks. A one-time probe approval is not ongoing runtime pricing. Zero daily or minute budgets prevent positive-price calls.
6. **API keys → Issue key**. Copy the value once into your server secret manager. This is a third credential, different from both the panel password and the vendor key. Choose an expiry (1–365 days). Use distinct apps for different trust domains.
7. Optional but recommended for hosted systems: run [Start-Gateway.cmd](../Start-Gateway.cmd) using the same account/profile. It shares persisted decisions and keys, but serves only the 7 runtime routes, [Swagger UI](http://127.0.0.1:8787/docs), local assets and schema. You may close the admin panel. The panel port also accepts app keys on runtime routes for local testing. Do not run demo or serve on port 8787 at the same time.
8. Use **Test integration → List models** first. This reads eligibility locally without contacting a provider. Select an enabled target and check the consent box to send **one** real test; it can cost money. Review Usage. A normal caller uses its own server, not this admin screen.

For a no-cost rehearsal: `python -m uaireg demo --panel --port 8790`, use only the simulator's temporary keys, register `portal` with both channels and `demo-chat` plus `demo-embed`. The defaults are preapproved there. Use the demo origin on port 8790, not the separate gateway. Demo state disappears on exit.

## REST API

Inject these variables into the **server** process. Base URL is the origin without a trailing slash or `/v1`. Replace the placeholder in your secret store, not in a committed file.

~~~dotenv
UAIREG_URL=http://127.0.0.1:8787
UAIREG_APP_ID=portal
UAIREG_API_KEY=<application key>
~~~

The Integration Center generates examples for cURL, Python, Node.js, PHP, PowerShell, C#, Java and Go. The selected ID is explicit in generated request bodies. Using PowerShell:

~~~powershell
$headers = @{ Authorization = "Bearer $env:UAIREG_API_KEY" }
$base = $env:UAIREG_URL
$app = $env:UAIREG_APP_ID
$models = Invoke-RestMethod -Uri "$base/v1/runtime/models?app=$app&channel=chat" -Headers $headers -MaximumRedirection 0
$models | Format-Table model,target_id,default
~~~

Only after confirming price and authorization, send a prompt:

~~~powershell
$body = @{ app=$app; channel="chat"; operation="chat"; text="Hello" } | ConvertTo-Json
$result = Invoke-RestMethod -Uri "$base/v1/runtime/chat" -Headers $headers -Method Post -ContentType "application/json; charset=utf-8" -MaximumRedirection 0 -Body $body
$result.output
~~~

Without a default, include `target_id` from the list, not a vendor name. For embeddings change the endpoint to `/v1/runtime/invoke`, `channel` to `system` and `operation` to `embeddings`. A successful JSON response contains `target_id`, `operation`, `output` and `trace_id`. The native body accepts a single nonblank text up to 8,192 characters. `stream:true` uses buffered NDJSON. The HTTP body limit is 256 KiB and requires Content-Length for POST, PUT and PATCH.

**Interactive tools.** For Swagger use **Authorize** with just the application key, then try GET first. Clear authorization after use. The locally served UI does not persist credentials across reloads. The REST ZIP contains OpenAPI, a Postman collection and a `.http` file. Configure `base`, `app` and private `api_key` variables. Do not share environments or exported requests containing a key. The full owner contract is separate at [the admin port](http://127.0.0.1:8788/docs).

## OpenAI-compatible subset

| Method | Path | Behavior |
|---|---|---|
| GET | `/v1/models`, `/v1/models/{model}` | Only available Chat chat and System embeddings targets for this key. The registry uses account-qualified target IDs. |
| POST | `/v1/chat/completions` | One text completion. Supports user/assistant/system/developer messages and text parts, optional temperature, one token-limit field, and buffered SSE. |
| POST | `/v1/embeddings` | One string or one-element list; float vector or base64. |

The app key selects the application. Use an ID returned by the list or the literal `default` for the starred model in that channel. [OpenAI kit](../uaireg/kits/openai.zip): install the Python `openai` package, import `client` and call `client.models()`, `client.chat("Hello")` or `client.embeddings("Hello")`. The adapter follows the [chat](https://platform.openai.com/docs/api-reference/chat/create), [models](https://platform.openai.com/docs/api-reference/models/list) and [embeddings](https://platform.openai.com/docs/api-reference/embeddings/create) request patterns only. No Responses API, native token streaming, image messages, tools, batch input or fabricated token billing. Unsupported request fields are rejected. Gateway failures use UAIREG error envelopes.

## Downloads by environment

![SDK library in the English panel](images/integration-sdk-en.png)

| System | Bundled entry points |
|---|---|
| Python, Django, FastAPI, Flask | `uaireg_client.Client`; host views, router with authorization dependency, blueprint with an authentication decorator |
| Odoo, ERPNext / Frappe | Odoo abstract service or whitelisted Frappe methods. Import into a custom module. Admin-only defaults. |
| PHP, Laravel, Symfony | `UAIREG\Service` using PHP cURL; register a container provider or factory. |
| WordPress, Moodle, OJS | WordPress plugin with admin REST endpoints, Moodle helper requiring capability and sesskey, journal-specific OJS callback |
| Node.js / TypeScript, Express, NestJS, Next.js | ESM service, middleware router, injectable service, server-only handlers |
| Java, Spring Boot, Kotlin | Java 17 source, configuration bean or Kotlin facade |
| .NET, ASP.NET Core | .NET 10 client and service registration extension |
| PowerShell, Ruby / Rails, Go, Oracle APEX | Module, Ruby service, standard-library package, PL/SQL package with Web Credential |
| Android, iOS, Flutter, React Native, browser | Session-authenticated host model list helpers, not direct gateway clients |
| REST API, OpenAI SDK | Importable API contract and Python compatibility wrapper |

These 32 downloads include libraries, adapters, examples and a contract; they are not 32 certified products. Install host dependencies, configure host authorization/CSRF controls and test in staging. [Verification scope](verification.md). Archive SHA-256 is checked in the panel before saving. The manifest is served from the same origin, not a detached signature.

## Usage, troubleshooting and operations

- Usage is counted on accepted dispatches via application keys. List calls and pre-dispatch denials are excluded. Minute and day buckets use UTC; all keys for the same app share limits. The workspace also limits each app and each connection per minute. Reservations remain counted on failed requests. If a process stops mid-call, total may exceed successes plus failures. History retains 31 active UTC days plus lifetime totals per app and target. Displayed USD is an estimate, not the provider invoice.
- HTTP 401: confirm the credential is a valid unexpired app key. HTTP 403: inspect app status, grants, the matching activation, channel, check expiry and default. HTTP 422: check request schema. HTTP 429: check daily request limit, minute limits, estimate and ceilings. HTTP 502: inspect the connection and latest usability evidence. Use `error.code` and `error.trace_id` without logging credentials or user content. Do not blindly retry paid POSTs.
- Pause stops new access without deleting keys. Rotation revokes the previous key immediately. For a rolling deployment issue a second key, update your server, test it, then revoke the first. In-flight requests may still complete. Portable backup restores disabled apps without keys, activations or usage.
- Loopback refers to the calling computer. For a separate host, use a private authenticated HTTPS boundary terminating at the runtime-only service. Configure trusted host and origin handling explicitly; never publish the owner port or simulator. Protect Swagger and redact request headers in upstream logs.
- Build after editing bridge sources: `npm ci --ignore-scripts`, `npm run check:sdk`, `python -m tools.contracts`, `python -m tools.kits`, then verify and rebuild the wheel. Swagger UI is served from the vendored `swagger-ui-dist` 5.36.0 bundle; keep its [license](../uaireg/swagger/LICENSE), [notice](../uaireg/swagger/NOTICE) and bundle license file.
