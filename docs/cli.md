# CLI reference

[Edit a provider endpoint or move one account](catalog.md#cli) with `catalog endpoint` or `connection rebind`. For `connection add` or `connection rotate`, optional `--endpoint` is an expected address check, not a change of destination.

Start `uaireg panel --profile workspace --port 8788` first to manage credentials and [applications](integration-center.md). In a second console run `uaireg gateway --profile workspace --port 8787` for runtime only. Both use the same OS account and profile. Do not start `serve` or `demo --panel` on that port concurrently. `gateway` uses issued application keys rather than `UAIREG_TOKEN`.

[Smart groups and preferences](groups.md) · Use `group list` to obtain an ID, then `models list --group auto.type.text` or `check connect --group auto.personal.favorite --dry-run`. Mark preferences via `preference favorite TARGET_ID on` and `preference later TARGET_ID off`.

Run `python -m uaireg` or the installed `uaireg` entry point. Global flags can appear before or after a subcommand: `--profile NAME`, `--storage sqlite|file`, `--path PRIVATE_DIR`, `--lang en|ar`, `--format table|json`, `--non-interactive`, `--version`, `--help`. Use the exact data location recorded at initialization. For the file backend the path can also end in settings.json. Run from outside the checkout for custom relative data paths. Placeholder identifiers below must be replaced by actual returned IDs. The simulator is isolated and exits with 0 only when its intended outcomes hold.

~~~sh
uaireg demo
uaireg demo --storage file --lang ar
uaireg demo --panel --port 8787
uaireg init --profile campus --storage sqlite
uaireg init --profile lab --storage file --path /private/lab/settings.json
uaireg profile use campus
uaireg providers list
uaireg providers show openai --format json
uaireg connection add research --provider mock --key-prompt
uaireg connection list
uaireg connection test research
uaireg models discover --connection research
uaireg models list --connection research --format json
uaireg group create research-chat --selected TARGET1,TARGET3
uaireg group create by-provider --filter provider=mock
uaireg group edit research-chat --selected TARGET1
uaireg group list
uaireg group delete by-provider
~~~

Use `--key-stdin` with a protected non-terminal pipe, `--key-prompt` on a trusted TTY or `--secret-ref UAIREG_SECRET_RESEARCH`. No inline vendor key flag. Never put the value in a shell command. Additional fields use repeated `--option project=NAME` etc. Inspect providers show in JSON for available fields. For connections without auth omit the credential source.

## Browse before registration

See [the catalog guide](catalog.md) for the panel, catalog list/models/refresh, approval and account import. Providers list now includes reference definitions; inspect adapter before requesting credentials.

## Checks and limits

~~~sh
uaireg check connect --all
uaireg check use --group research-chat --operation chat --dry-run
uaireg check both --selected TARGET1,TARGET3 --operation auto --budget-usd 0.05
uaireg check both --model TARGET1 --operation chat --max-requests 2
uaireg models discover --connection research --then-check both --all --operation auto --budget-usd 0.05
uaireg models manual --connection research --model NATIVE_ID --operation chat
uaireg runs list
uaireg runs show RUN --format json
uaireg runs cancel RUN
uaireg runs resume RUN
uaireg runs retry RUN --failed-only --budget-usd 0.05
~~~

Select exactly one scope. Combined discovery never expands to the global list; a failed/incomplete discovery starts no checks. `use` requires recent evidence; `both` orders connect before use. Dry-run does not contact providers. Use `--idempotency-key REQUEST_ID` for a repeatable batch request. `--budget-usd`, `--max-requests`, `--timeout`, `--concurrency`, `--max-tokens`, `--max-media` only tighten owner policy. The v1 worker is intentionally serial. Use JSON to inspect all reasons including skips, latest success, latency, expiry and version. A request reservation is conservative, not an invoice.

## Approval and maintenance

~~~sh
uaireg models status --all
uaireg models enable --model TARGET1 --app portal --channel chat --operation chat --default
uaireg models enable --model TARGET2 --app portal --channel system --operation embeddings --default
uaireg models enable --selected TARGET1,TARGET3 --app portal --channel both --operation chat --dry-run
uaireg models active --app portal --channel chat
uaireg models default --model TARGET1 --app portal --channel chat --operation chat --revision 2
uaireg chat --app portal --confirm
uaireg invoke --app portal --channel system --operation embeddings --confirm
uaireg models disable --model TARGET1 --app portal --channel chat --operation chat
uaireg connection rotate research --key-prompt
uaireg connection disable research
uaireg connection delete research
uaireg config export --redacted --output ./public-settings.json
uaireg policy show --format json
uaireg policy set --input policy.json
uaireg audit list --format json
uaireg snapshot backup /private/registry.snapshot
uaireg snapshot restore /private/registry.snapshot
uaireg storage migrate --to file --destination /private/new-store
uaireg providers update registry.json --signature registry.sig
uaireg providers rollback
uaireg serve --port 8787
~~~

These illustrate individual commands, not a script: do not delete credentials or restore over a populated store. Invocation reads standard input until EOF, up to 8192 characters. Use `--model TARGET_ID` for an explicit authorized choice. An omitted ID requires the channel default. No direct vendor ID bypass.

For a single usability request, the panel and REST also offer [one-time owner approval](api.md#one-time-approval). The ordinary CLI budget flag does not grant this permission.

**Cost settings** are owner-managed decimal estimates per request for each named connection and operation, not vendor price catalogs. Only mock is intrinsically free. Establish a conservative upper estimate for both probes and runtime input sizes before enabling an operation. Unknown prices block requests even if a budget was provided. Policy and run budget both default to zero. A sample for a confirmed free, offline local connection named local-lab:

~~~json
{"prices":{"local-lab":{"chat":"0"}},"budget_usd":"0","runtime_budget_usd":"0","max_tokens":16,"max_requests":30,"ttl":3600}
~~~

Runtime accounting is per UTC minute per application and connection. Check budgets are per run, not a daily or cross-worker tenant cap. Use vendor-side spending controls.

| Exit | Meaning |
|---|---|
| 0 | success or valid preview |
| 1 | internal, storage or protection failure |
| 2 | invalid arguments, scope or conflict |
| 3 | access or credential rejection |
| 4 | failed, skipped, pending or inconclusive work; expected for all four mock rows |
| 5 | cost/request policy blocked all relevant work |
| 130 | cancellation |

With JSON output stdout is for the result, stderr for sanitized errors. Human-language output is not a parsing contract.
