# Change log

## 0.4.1 — Provider endpoint management

- Added the English platform and integration guide, MIT licensing, author metadata, contribution templates and notices for third-party assets. Download archives now include the MIT license.
- Kept private profile storage outside public source checkouts even when local design inputs are absent.
- Fixed the quick-start demo on systems where the temporary folder is reached through an alias, without relaxing profile path checks.
- Added persistent Edit endpoint, Reconfirm and Restore original actions for owner-approved compatible providers, with English and Arabic labels.
- Existing accounts remain pinned. Optional explicit account move requires a replacement credential and a matching version, resets evidence, activations and estimates, and retains target IDs.
- Added owner API/CLI methods, conflict handling, destination audit events and tests using simulated responses.

## 0.4.0 — 2026-12-19 UTC

- Bilingual Integration Center: owner-managed apps, target/group grants, channel and activation checks, scoped keys, pause/rotation/revocation, daily and minute limits, usage summaries, pricing and opt-in tests.
- Runtime-only gateway, native REST and bounded OpenAI chat/embeddings/model routes; interactive, self-hosted Swagger on both services.
- Eight generated code formats, 32 downloadable kits including REST/Postman, host-specific bridges and secret-free mobile helpers. See [guide](docs/integration-center.md) and [verification](docs/verification.md).
- No mandatory data migration. Older static identities retain their existing behavior. Linked custom groups require owner edits; unlink before deletion. Portable snapshots omit keys and pause applications.

## 0.3.0 — 2026-12-19 UTC

- Add 38 built-in model groups and automatically derive company, provider and account groups for existing and new workspaces. Preserve manual groups, language-independent IDs, and account separation.
- Add per-actor favorites and saved-for-later controls in the panel, CLI, Python and REST. No change to channel approvals or billing.
- Add Arabic/English group directory, search, live counts, group drill-down, and membership checks before a scoped run. Extend versioned contracts and test the responsive panel.

## 0.2.1 — 2026-12-19 UTC

- Show skipped usability attempts and reasons, including checks from previous releases. A skip does not overwrite valid evidence. Report actual batch outcomes rather than a generic completion message.
- Add one-request owner approval for a selected chat or embedding model. Require a positive estimate, an explicit matching budget, a frozen plan and an idempotency key. Do not change profile policy, saved keys, runtime budget or activation.
- Ignore Gemini thought parts when validating text. A token-limited response with no visible text cannot enable a model.

## 0.2.0 — 2026-12-18 UTC

- Open the bilingual provider directory before any account checks. Bundle public facts for all 332 source providers and 10,390 provider/model pairs, plus two local/generic entries. Add server-side search, pagination, manual refresh and exact-ID account linking.
- Add local persistent panel launcher, temporary login, optional compatible endpoint approval and four additional connection templates. Updating public metadata never changes the endpoint of a saved credential.
- Fix a Windows race when concurrent registry requests release the lock file during path checks. Keep progress visible until the account view has refreshed.
- Existing active targets remain separate from the public inventory. The four synthetic models are under Model registry in demo only. Extend OpenAPI, CLI, SDK and offline browser tests. No paid vendor calls.

## 0.1.0 — 2026-12-18 UTC

- First runnable release from the Arabic 1.0 specification. Embedded Python registry, encrypted SQLite/file persistence, signed compatible overlays and isolated mock flow.
- Frozen check plans, cost reservations, run recovery, operation-specific history, explicit defaults, expiry and credential invalidation.
- CLI, REST v1, bilingual panel, contracts, PHP / TypeScript / JVM / .NET clients, examples, migration and encrypted credential-free snapshots.
- Local verification only. See [evidence and exclusions](docs/verification.md), [provider review](docs/providers.md) and [language matrix](docs/integrations.md). No vendor-live qualification or published package.
- Next milestones: live contract qualification with approved accounts, scale/retention work, native provider streams and reviewed media-specific probes, then OS/host certification.
