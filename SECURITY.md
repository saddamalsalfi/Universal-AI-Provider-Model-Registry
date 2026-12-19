# Security policy

## Reporting a vulnerability

Please do not publish a security report in an issue, pull request or discussion. Use **Security → Report a vulnerability** on the [repository security page](https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry/security) if available. Otherwise contact [the maintainer](https://github.com/saddamalsalfi) through an established private channel. If you need a private contact route, ask for one without sharing details.

Include the affected version or commit, operating system, storage engine, expected and observed authorization behavior, and the smallest reproducer possible with synthetic data. Redact all credentials, private endpoints, file paths, user content and authentication headers. Please allow time for private investigation and a coordinated fix.

## Scope

The current development branch is the starting point for fixes. Older releases do not have a separate support commitment. Tests use simulated providers; they do not certify deployed systems or third-party integrations.

## If a credential may have leaked

- Revoke provider keys with their issuer; deleting a connection locally does not revoke a remote key.
- Pause an application or revoke its exposed key in Integration Center. Replace any affected server secrets.
- Stop a compromised panel session. Review audit history, backups and access to the OS account before resuming.
- Keep the owner panel and demo local. Only authorized backend services should possess application keys.

Read [security review](docs/security-review.md), [deployment and recovery](docs/operations.md) and [integration boundaries](docs/integration-center.md) before connecting accounts.
