# Installation, upgrade and recovery

## Install

Use a trusted Python distribution ≥3.11 with SQLite JSON support. The exercised configuration is in [verification](verification.md). Install uv, then `uv sync --locked --extra server --no-install-project` from the checkout. This installs the pinned dependency graph and runs the package directly from source. Use `.venv/bin/python -m uaireg` (Windows: `.venv\Scripts\python.exe -m uaireg`). A normal `uv sync --locked --extra server` additionally installs the console entry point if permitted by host application control. A wheel can be installed with `python -m pip install "./dist/uaireg-0.4.1-py3-none-any.whl[server]"`. Keep the server extra off for core-only deployments. Add the cloud extra for ADC/Bedrock, or keyring on hosts with Secret Service/macOS Keychain. Linux services without an approved OS backend need secret injection. The local demo supplies an ephemeral 32-byte master and never requires network after dependency installation.

For a personal desktop workspace launch `python -m uaireg panel --profile workspace`, or double-click Start-UAIREG.cmd on Windows. Pick a private, temporary admin password and enter it in the browser at http://127.0.0.1:8788/. Keep the terminal open; Ctrl+C ends this session. Unlike demo, this retains private account data. Unlike serve, it uses a separate, newly generated service token and a local password exchange for the current run. See [catalog](catalog.md).

## Persistent applications

[Start the Integration Center](integration-center.md) in the existing profile; it adds records lazily. Back up before upgrading. Run `uaireg gateway --profile workspace --port 8787` to serve only application keys. Stop the old process before restarting after updates. Different processes must point to the same local store under the same OS account. Avoid copying a live database, its key material, or a writable profile across hosts. In a portable restore issue new application keys, re-enable integrations and recheck/reapprove models. Rolling back source files does not roll back profile data or provider charges.

## Location and identity

Use dedicated, non-shared directories **outside** the checkout, web root and synchronized folders. The OS user data directory (platformdirs, app name uaireg) can be replaced with UAIREG_HOME. CLI profiles default to UAIREG_HOME/profiles/NAME. Python's local workspace uses the same default. Other workspaces use UAIREG_HOME/workspaces/WORKSPACE/NAME unless an explicit directory is provided. For common storage pass the CLI directory to Python. Keep one workspace/profile per physical directory; never share a store between tenants. New Unix directories use 0700 and files 0600; existing insecure stores are rejected. Windows requires the current user as owner and a private DACL. Start the panel from a normal, non-elevated terminal so new files belong to your user rather than the Administrators group. Avoid junctions, network shares and writable ancestors.

- When set, UAIREG_MASTER_KEY is an externally injected, strict base64 representation of **32 random bytes**. Keep it in a secrets manager, never in source, command history or the data directory. Protect process environment access. Preserve this key separately for cross-machine recovery.
- Otherwise Windows uses a random master wrapped by current-user DPAPI under UAIREG_HOME/vault. Other systems require a supported secure keyring. Failure blocks saving credentials. A device-bound key is not portable. Choose an independently recoverable key before production use.
- UAIREG_SECRET_NAME variables are host-supplied provider references. Their values are not persisted. Rebind changes with connection rotate. UAIREG_TOKEN is a different, random service bearer token, 32+ characters. Use a runtime-only identity rather than the CLI owner token for production apps.
- UAIREG_ALLOWED_ENDPOINTS is an exact comma-separated allowlist for HTTPS compatible services with base path and no trailing slash. UAIREG_REGISTRY_TRUST is an independently provisioned Ed25519 public key in hex. Do not trust a key bundled with an update.

## Upgrade and migrate

1. Stop all writers, background tasks and the server; inspect runs. Resolve or cancel pending work before switching stores.
2. Back up with `uaireg snapshot backup /secure/new.snapshot`. Test recovery on a new directory under an isolated home. Save the previous application wheel and locks. Never make plaintext credential dumps.
3. Update in a fresh virtual environment, run offline acceptance, and verify the installed schema. Storage v1 rejects future versions rather than guessing. No v2 migration is claimed.
4. Move engines with `uaireg storage migrate --to file --destination /private/campus-file` or `--to sqlite` with a different new directory. The source remains intact; the CLI changes profiles.json only after reading back and comparing canonical state. On failure leave the source selected, inspect permissions/disk space and retry to a fresh directory. For a reverse move use a fresh destination rather than overwriting stale state.
5. Reopen, inspect targets and defaults, and resume only reviewed work. The migration copy contains protected live credentials; protect and retire the old source after acceptance. Do not roll back to an obsolete secret set.

## Restore a portable snapshot

Use the same master through an independent channel. Under a fresh UAIREG_HOME create an empty profile with the same name (either engine) and run `uaireg snapshot restore /secure/new.snapshot`. The envelope is authenticated; corrupt, wrong-key, wrong-profile and nonempty destinations fail. Snapshot backups deliberately omit all provider secrets, references, current health and activation, retaining redacted history and model definitions. All undeleted connections return disabled. Check tombstones against your current revocation records; rotate only explicitly reapproved accounts, then recheck and enable. A historical name may return, but never its deleted key. Cross-directory recovery was exercised; a second physical host was not.

**Retention:** local history is retained until the administrator retires the profile. Establish retention/rotation limits externally; schedule secure snapshots and removal of obsolete copies. Local deletion does not revoke a vendor token or guarantee physical erasure from journals, media, backups or memory. Revoke at the issuing provider and rotate compromised credentials independently.

## Distribution

Build with `python -m hatchling build -t wheel` in a build environment with hatchling installed. The Dockerfile consumes that wheel, runs as an unprivileged UID and defaults to the isolated CLI demo. The container path is a recipe, not a tested image; pin base images and dependencies in the deployment pipeline. The built-in server binds loopback. Use a trusted TLS ingress and scoped identities for network access, never publish the simulator or its bootstrap endpoint.
