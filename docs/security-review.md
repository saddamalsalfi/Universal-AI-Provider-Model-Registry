# Security review

## 0.4.1 · Changing an approved endpoint

Initial approval still requires the packaged candidate. Changes require an owner, an already approved compatible provider, its expected URL and a second matching value. Editing does not issue a provider request or move stored keys. Transport still validates resolved addresses and TLS and blocks redirects. Configure `UAIREG_ALLOWED_ENDPOINTS` to narrow replacement choices to reviewed HTTPS services. Provider URLs are public configuration and recorded in the audit log; do not embed credentials in paths.

Existing connection snapshots never follow default changes. A separate owner action checks the selected account version and current provider URL and requires a newly supplied key. The operation invalidates previous checks, estimates and activations. It does not revoke credentials at the previous vendor or cancel requests already dispatched there. See [tests](../tests/test_endpoint.py).

## 0.4.0 · Application credentials

Each app key contains a public identifier and a random 36-byte secret. Only its SHA-256 digest and metadata are persisted. Bearer keys are scoped to runtime routes, revalidated in the transaction doing dispatch, and compared in constant time. The owner is trusted; embedded Python handles are not a sandbox for untrusted code. The gateway publishes no admin handlers or admin token. Never forward a panel token to user-controlled hosts. The server binds loopback. Use authenticated host sessions and rate limiting upstream for network deployments. Do not share logs, screen captures or Swagger requests containing credentials. See the [REST security checklist](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

Only an owner can modify linked manual groups. Grants do not override channel checks, expiry or approval. The dispatch reservation covers all keys of one app and is checked with workspace limits. Existing static identities are separate from app-key accounting. Revocation applies to new authorization checks, not a provider call already dispatched. Backup strips integration keys and disables apps. Per-app usage is not an invoice. Bundled Swagger uses local assets and same-origin requests, no external validator and no persisted authorization. Review the UI distribution and license notices on update. Download hashes detect mismatched files, not compromise of the issuing service.

## 0.2.1 · One-request consent

A zero standing budget still blocks unattended paid probes. An authenticated owner can explicitly approve one positive estimate for a single chat/embeddings test instead. The estimate must equal the request budget and cannot exceed a positive profile ceiling. Existing nonzero policy prices cannot be lowered. The plan fingerprint is a change detector, not a capability or authentication token. The owner role, idempotency key, active connection, version, current connection evidence and server-side reservation remain required. Consent does not carry to retry, runtime, another target or another operation. [Contract and limits](api.md#one-time-approval).

## 0.2.0 · Directory and local administration

- Treat community names, descriptions, model capabilities and prices as untrusted display metadata. The bundle includes its upstream license. Updates are independent of signed provider policy. They use a fixed, unauthenticated public endpoint and cannot approve a destination, add a credential or enable a model. A public refresh reveals the service IP to the source.
- A candidate URL is an **unverified** hint in the packaged snapshot, not proof of domain ownership. Owner confirmation stores only the exact matching endpoint. Independently verify the destination with the vendor before approving. A reference-only record has no key form. A compromised approved destination would receive credentials sent to it.
- The local panel binds to IPv4 loopback, requires a new interactive password (12–256 characters) for each run and exchanges it for an in-memory admin bearer. Five failed attempts in a minute block further attempts for the remainder of the window. Stop the service to invalidate all bearer copies. Local processes, extensions and the OS account remain trusted. Do not expose the desktop session to a network. Use a separately authenticated service for multi-user hosting.
- A successful listing is not inference evidence. Imports start disabled, and the public cost fields do not grant a probe budget. [Coverage and limits](verification.md) · [Directory contract](catalog.md).

## 0.1.0 · Original review

Scope: author review and deterministic checks, 2026-12-18 UTC. Not a penetration test, external certification, or permission to release unreviewed adapters. Controls are informed by [OWASP secret management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [OWASP SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [provider key safety](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety).

## Boundaries

- The embedded process, service operator, independent master key source, OS account and private data directory are trusted. A malicious process under the same OS account can access the store or process; roles are application controls, not a sandbox around Python plugins.
- API callers, vendor data, model names, catalogs and browser inputs are untrusted. Map tokens to preconfigured identities and independent stores before any resource access. Keep control plane and application identities separate.
- Administrative UI traffic stays same-origin, no cookie authentication or permissive CORS. Restrict framing with CSP; do not reverse-proxy simulation. The owner console is not an end-user chat widget. Service tokens remain in browser memory for the admin session only. Provide TLS, token expiry, revocation, request rate limits and access log suppression at the host. Do not collect raw bodies, exceptions containing request arguments, dumps or third-party analytics.

| Principal | Allowed | Excluded |
|---|---|---|
| owner | all operations, migration, policy, backups, catalog | no API to retrieve a saved plaintext key |
| credentials | register/replace/disable/delete local credential, endpoint within policy, test | no execution, activation or policy changes |
| operator | discover/manual, groups, plans, run controls, status | no destination changes, raised ceilings, activation or invocation |
| admin | inspect management targets, activate approved app/channels, list effective choices | no credentials, execution or policy override |
| runtime | list/invoke authorized app/channel only | no management reads, ID bypass, disabled choices or cross-app selection |
| audit | inspect redacted traces, reports and export | no mutations or raw prompts |

## Controls and evidence

| Threat | Control and tests |
|---|---|
| Plaintext disclosure | Hidden prompt/protected stdin; AES-GCM 256-bit key and 96-bit random nonce per write with authenticated workspace/profile/connection/provider/endpoint/version context. External secret change detection by keyed authenticator. Safe status fields, no raw HTTP exceptions at CLI/REST. T14 and snapshot tests |
| Stale evidence / cross-account calls | Independent connection snapshots, expiry checks, monotonic sequence, compare-and-save revision, no implicit fallback; T01, T09–T13, T17 |
| SSRF / credential forwarding | Fixed catalog bases, HTTPS port 443; validated resolved public addresses, numeric connect with original SNI, no redirects. Two fixed unauthenticated loopback exceptions. Test T15 uses synthetic responses, not a live TLS adversarial test |
| Malicious model / prompt injection | Bounded response and input, model-ID validation and escaped output, no execution of tool calls or scripts. Probe evidence checks beyond status code. T02, T04, T07 |
| Overspend | Zero default budgets, per-request estimates, pre-dispatch reservation, no automatic replay of ambiguous inference. T08/T10/T13. Unknown prices block sends |
| Durability and recovery | Private paths, locks, atomic file swap, transactional unique indexes, verified migration, fail-closed restore. T12, T18 and backup tests |
| Supply chain | uv.lock with PyPI hashes, package-lock.json with npm integrity, no bundled secrets, editable build and dependency scans. See [verification](verification.md) |

## Remaining risks and release gates

The runtime and checker do not impose a vendor-wide hard invoice cap. Account pricing, tokenizer behavior, media charges and evolving protocols require owner review. The serial worker is process-local; cancellation cannot retract a dispatched call. Runtime health and usage are not a distributed quota service. Metadata retention and catalog breadth can grow storage and snapshot cost. Audit records are not tamper-proof. Symlink and owner checks require trusted, non-writable path ancestors; hostile races against locally compromised accounts are out of scope. DPAPI is machine/user bound. The portable snapshot strips credentials, not a complete recovery of production authorization. AWS/ADC identity lifecycle is delegated to the deployment; do not grant cloud identity to a tenant able to select an unreviewed resource. No live cloud, external TLS, cross-device, third-party plugin or mobile security tests were performed.

**Stop shipment** for known exploitable high/critical findings, secret exposure, incomplete review of trusted destinations, unreviewed live adapters or failed isolation/approval tests. Re-run audit on the installed release set including optional extras, scan artifacts with an independent secret scanner and verify recovery on the deployment OS before release. Scanner results are time-specific, not a guarantee.
