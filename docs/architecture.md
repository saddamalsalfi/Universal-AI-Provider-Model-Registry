# Architecture and data dictionary

**ADR-001.** Python 3.11+ provides a portable embedded API, SQLite, typed validation and the same process model for CLI and web. A single decision path prevents language-specific clients from granting a model. The cost is serialized writes and snapshot memory; this is not a distributed queue or high-volume catalog.

~~~text
CLI / Python / FastAPI + panel / HTTP SDKs
                Registry (identity, workspace, profile)
          ┌──────────┬──────────────┬──────────────┐
          Checks     Runtime        Provider snapshots
          └────┬─────┴──────┬───────┘
            Store          Vault → Adapter → pinned HTTP or mock
       SQLite | JSON
~~~

| Entity | Identity and invariant |
|---|---|
| profile | One workspace and one profile per physical store. Includes owner, UI language, policy, schema, sequence, revision and catalog watermark. The CLI's private profiles.json only selects location, engine and language. |
| connections / credentials | Immutable connection IDs, unique reserved names including tombstones. Provider and endpoint snapshot, options and version. Encrypted secret or encrypted reference authenticator keyed by connection. Rotation invalidates current state and permissions. |
| targets | Stable random ID within this store. Unique connection and exact native model. Region, project and deployment are connection-scoped; create a distinct connection for a distinct deployment. Host and developer are different fields. Null means unavailable metadata, not a price of zero. |
| groups | Explicit IDs or ANDed equality filters (provider/connection/operation/status); membership materialized when planning. Empty or mixed scopes fail closed. |
| check_runs | Frozen identity, target versions, operation, sequence, limits, requests/reservations, inflight marker, append-only stage results and summary. Results are nested records, not separate SQL tables. Shared connection evidence never promotes rows to reachable. |
| current_status | Latest accepted connect or per-operation use evidence, independent last_success. Timestamped UTC. Older sequence, outdated version and skipped work cannot overwrite evidence. A successful inference may substitute for unavailable metadata. |
| activations | (app, channel, operation, target) plus requested enabled/default. Effective is calculated at read, pre-save and invocation. A unique partial SQLite index plus transaction logic protect defaults. |
| requests / usage | Actor-scoped request digests and per-minute runtime accounting by app and connection. No chat text. |
| audit_events / providers | Redacted event codes and signed compatible overlays. Existing connection definitions stay pinned through catalog changes. |

**State transitions.** New → checked → usable → explicitly enabled. Failure or expiry suspends serving. A fresh success can restore prior intent only under the same authorization. Failed credentials, disable, deletion and rotation clear consent. A disabled default never routes to another model. Pending and ambiguous requests are not success. The caller can explicitly retry failed-only work; a crashed unknown send is retained for review.

**Transaction model.** SQLite schema v1 uses JSON payloads per entity with parameterized writes, unique indexes, FULL synchronous commits and transaction rollback; the initial migration runs inside BEGIN IMMEDIATE. File v1 uses a process lock, owner-only temporary file, fsync and same-directory replace. Unsupported versions are rejected. The checker durably reserves before network I/O, releases the store lock for I/O, and compares versions on return. One worker per run; account file locks serialize check sends. Runtime uses separate accounting, not that scheduler. Logical state is loaded per transaction; bound history and deploy a single supervised writer service for larger workloads.

**Application gateway (0.4).** The owner maintains profile.integrations, indexed by stable application ID. Each record includes allowed target IDs, shared group IDs, channels, daily request and USD ceilings, per-minute count, state and credential metadata. Existing profiles default to no registered apps. Provider credentials stay in the vault. An app key maps to a runtime actor with no management routes. The decision path is authentication → allowed targets or dynamic membership → effective activation for app, operation and channel → atomic app/workspace reservation → adapter → result accounting. Usage records under the integration: prefix store cumulative and target totals, rolling active-day counters and the current UTC minute. No prompt or completion is required in these counters. The administrative and gateway processes share the same local store, so rechecking permissions does not require a restart. See [Integration Center](integration-center.md).

**Smart group projection (0.3).** The runtime calculates visible effective activations, evidence and last skips once per local inventory. The group directory derives both counts and row membership from this snapshot. Fixed definitions live in code; provider and account descriptors depend on non-deleted connections. Sparse personal flags are stored in profile.model_preferences by actor and target ID, not in the shared groups table or in channel defaults. The panel binds the snapshot membership to a group check through the expected set; actual target IDs are frozen at enqueue. See [membership rules](groups.md).

**Contract versioning.** REST major v1, provider schema 1, storage schema 1, distribution 0.4.1. Added optional response fields are compatible. Breaking request, protocol or storage changes require a new version and migration/rollback tests. SDKs do not implement independent permission policy.
