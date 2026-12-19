# UAIREG client packages

Server processes only: supply the registry base URI (without /v1) and a runtime-scoped application token, never a vendor key. Use the host's session API from browsers and mobile apps. See [integration recipes](../docs/integrations.md).

- Python: import `uaireg.sdk.Client` or `AsyncClient`.
- PHP ≥8.2 + ext-curl: local Composer path repository `sdk/php`, PSR-4 namespace `UAIREG`.
- Node ≥20: `npm run check:sdk`, then install the package in `sdk/typescript`.
- JVM ≥17: compile `sdk/jvm/src/io/uaireg/*.java`; Client returns JSON, not a parsed Java object. RuntimeModel is a generated wire record; map JSON default to isDefault in your codec.
- .NET 10: `dotnet pack sdk/dotnet -o dist`, import `Uaireg.Client`; dispose the long-lived client at host shutdown.

Clients fail on redirects and unexpected HTTP status. No retry of potentially billable calls. The JSON contracts in contracts/v1 are authoritative. No packages have been published.
