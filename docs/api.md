# REST v1 and direct library

[OpenAPI 3.1](../contracts/v1/openapi.json) · [Check schema](../contracts/v1/check.schema.json) · [Examples](../contracts/v1/examples/) · [SDKs](../sdk/)

## Integration Center and runtime-only API

[Walkthrough and requests](integration-center.md) · [Runtime-only schema](../contracts/v1/runtime.openapi.json) · [REST/Postman ZIP](../uaireg/kits/rest.zip). Open `/docs` for interactive Swagger; `/v1/openapi.json` returns the contract for the current process. The gateway exposes only runtime operations, documentation and schema. Administrative calls below require the owner on the panel/serve process, never an application key.

| Relative to /v1 | Method and meaning |
|---|---|
| integrations | GET apps with key metadata, effective activations and usage. POST `{"id":"portal","name":"Portal","channels":["chat"],"groups":["auto.type.text"],"rpm":30,"daily_requests":1000,"daily_usd":"0"}` |
| integrations/{id} | PUT full specification; PATCH `{"enabled":false}` to pause |
| integrations/{id}/keys | POST `{"label":"production","days":90}`; use optional `replace` with key ID for atomic rotation. Only the creation response includes `api_key`. |
| integrations/{id}/keys/{kid} | DELETE revokes one key |
| integration-policy | GET policy; PUT `{"connection":"account","operation":"chat","estimate_usd":"0.02","runtime_budget_usd":"0.10","max_tokens":128}`. Illustrative values, not vendor prices. |
| kits, kits/{kit} | GET manifest or listed archive |
| models, models/{model} | GET effective models with an application bearer |
| chat/completions, embeddings | POST text-only Chat Completions or one embedding, application bearer |

The sample group must exist in the target workspace. The panel/serve factory accepts dynamically issued keys only when bound to a single owner store. Multi-identity factories retain their explicit mappings; use a separate single-profile gateway to serve dynamic keys. Runtime-key principals have an explicit route allowlist. Native endpoints below also support the existing static identities.

## One-time approval

POST /v1/checks with a single target, mode `use` or `both` and `dry_run: true`. The preview does not contact the vendor. Resolve any `blocked_reason` first. If the plan needs funding, an authenticated owner sees an `approval_offer` for supported chat or embedding probes. Other callers use standing policy. A `null` estimate means the owner must first obtain an estimate from an appropriate rate source. Public text rates prefill an editable suggestion for 64 input tokens and the planned output limit rounded up to a microdollar; they do not authorize a send.

For a one-time request, explicitly confirm the target and price. POST the same scope, operation, mode and nonfinancial limits with dry_run false, a unique `Idempotency-Key` header, `approval.plan_id` from this preview, a positive `approval.estimate_usd` and the same amount in `limits.budget_usd`. An existing price is binding. Never automatically replay with a new key. The same key and payload return the existing run. A policy or plan change invalidates consent; the worker also checks a 15-minute window from run creation. Retry requires a new approval. No profile mutation is made.

Poll GET /v1/checks/{id}. Completed describes the workflow, not model access; inspect summary and results. GET /v1/activations returns the per-operation `last_skips` map for attempts newer than the last evidence on the same connection version. A skip never clears a valid prior success. New targets require a usable response to enable. The runtime budget is independent.

## Authentication

`uaireg serve` binds to 127.0.0.1:8787. The local owner token is injected via UAIREG_TOKEN. The optional panel is served at /. A shared service must bind pre-authenticated principals to stores on the server. Tokens belong in Authorization: Bearer, not query strings. Keep application tokens on trusted servers, validate host user/session access before forwarding, and do not grant runtime apps admin scope. The panel currently expects a complete management principal, not a runtime identity. The following factory does not create any provider connection:

~~~python
from uaireg import Registry, Identity
from uaireg.api import create_app

def build_api(data_dir, token):
    principal = Identity(actor="portal-service", roles={"runtime"},
                         apps={"portal"}, channels={"chat"})
    registry = Registry(data_dir, workspace="campus", profile="main", identity=principal)
    return create_app({token:registry}, hosts=["registry.example"])
~~~

TLS and exact Host/Origin forwarding are deployment requirements. The public contract routes and static assets contain no credentials. The temporary simulation exclusively permits mock connections and has a local bootstrap session; never publish it. The server accepts bounded content-length requests, no chunked writes. POSTs without payload can use an empty JSON object where the operation takes no body. Requests must not include a workspace ID to change tenants.

The explicit desktop `panel` launcher binds 127.0.0.1:8788 and adds a temporary local login. It is not offered in the shared application factory by default. [Catalog endpoints](catalog.md) separate provider metadata from the account targets below.

## Endpoints relative to /v1

| Operations | Role and notes |
|---|---|
| PUT catalog/{id}/endpoint | [Owner-approved base URL](catalog.md). Body: expected_endpoint, endpoint, confirm_endpoint. No network call or account change. |
| POST connections/{id}/rebind | Owner only. Body: endpoint, version, api_key. Replaces the account binding, resets active checks, activation and costs. Stale submissions yield 409. |
| GET providers, providers/{id}/schema | Catalog, no secret values |
| GET/POST connections; POST connections/{id}/rotate, /disable, /test; DELETE connections/{id} | Credential admin; operator may test; API key is write-only. Add/rotate accept optional expected_endpoint to detect stale forms. DELETE is local |
| POST connections/{id}/discover or /manual | Operator; optional then_check is synchronous, bounded by discovery |
| GET targets?limit=100&offset=0 | Paginated raw management table (limit 1–500) |
| GET/POST groups; PUT/DELETE groups/{id} | [Automatic and custom groups](groups.md); operators can create/edit custom groups only |
| PUT targets/{id}/preferences | Owner, operator or admin; kind = favorite or later, enabled = boolean. Per authenticated actor |
| POST checks; GET checks, checks/{id}; POST checks/{id}/cancel, /resume, /retry | Operator; auditor read only. POST returns 202 and a frozen plan, or a dry preview; poll by id. Cancellation is cooperative |
| GET/PUT activations | App admin; submit revision + changes, optional dry_run. Stale edits: HTTP 409 |
| GET audit | Auditor |
| GET runtime/models?app=portal&channel=chat | Effective options only. Optional operation filter |
| POST runtime/chat, runtime/invoke | Runtime principal. Pass text, app, channel, operation and optional target_id. Only activated targets are eligible |

~~~json
{"mode":"both","scope":{"type":"selected","target_ids":["t01","t03"]},"operation":"chat","limits":{"max_requests":6,"budget_usd":"0.10","concurrency":2},"dry_run":true}
~~~

Scope is a discriminated **oneOf**. For a real batch replace sample IDs and send a unique Idempotency-Key header with dry_run false. The same identity and body returns the existing run; changed body conflicts. Background work is in-process, not a durable queue. Following a crash, resume the stored run; an unfinished dispatch is classified ambiguous, not retransmitted. Review partial results and the stored reason before retrying failures.

For native runtime endpoints set stream=true to receive newline-delimited JSON deltas and a final done frame. This is **buffered service-level streaming**, not live token streaming from providers. No automatic tool execution. Error envelopes have error.code and error.trace_id. HTTP 401/403 mean missing or unauthorized identity, 422 bad input, 409 stale/idempotency conflict, 429 policy, 502 downstream failure. The service never returns raw provider exceptions.

**Embedding.** Serve the panel at the same origin (e.g. a same-origin iframe using src="/?lang=ar"). CSP restricts framing to self; use a dedicated admin origin and separate host chat component. Use the client examples in a session-protected endpoint for end users. No browser storage is needed. The Python facade mirrors the verbs via add, discover, manual, group, check, cancel, resume, retry, activations, save, active, invoke, stream, rotate, disable. See [the sample](../examples/python/local.py).
