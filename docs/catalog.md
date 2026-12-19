# Provider catalog · دليل المزوّدين

The directory is independent of profiles, keys, checks and activation. The shipped 2026-12-18 UTC snapshot contains **332 upstream providers and 10,390 provider/model records**. Adding a local Ollama entry and the generic compatible template gives **334** selectable directory entries, not 334 tested vendors. The mock connection appears only in the separate account registry and provider definitions. A model hosted at two providers counts twice. Names, lifecycle status, capabilities, context and output limits, public input/output prices and descriptions reflect the community source, not a guarantee by the host. Null means unknown.

## Desktop

1. Run Start-UAIREG.cmd on Windows or `python -m uaireg panel --profile workspace --port 8788` in your installed environment. Choose a temporary local login password. No vendor credential is needed to browse. Sign in at [English](http://127.0.0.1:8788/) or [العربية](http://127.0.0.1:8788/?lang=ar).
2. Choose a provider or All models. Search by provider name/ID, model ID, family or display name. Inspect any model before linking an account. The refresh button fetches only public JSON and keeps the last usable copy on failure. The bundled catalog works offline.
3. For a supported protocol, choose Add API key or Add connection. Inspect the destination and enter the credential only in the password field. Check connection tests access to the account list, not inference. Discover only loads the provider's paged account-specific inventory. To link a specific public ID without listing, open a model and choose Add to account list or Add & check connection. Use manual entry for deployment-specific IDs and models not present in the directory. Only structurally valid native IDs are importable.
4. Account models are created disabled. Public catalog facts never authorize use, fund a billable request or indicate a successful check. Connect and Use checks stay separate. Configure financial policy and explicitly approve per channel. The original demo can browse the installed catalog but only mock credentials and targets can be registered in that isolated session.

## Binding and trust

- **22 ready**: reviewed built-in routing templates including local and configurable services. Configured does not equal a successful live call. Check [provider limitations](providers.md).
- **276 require approval**: the bundled snapshot labels them as OpenAI-compatible and supplies a structurally acceptable HTTPS endpoint. An owner must verify the vendor and URL independently, then type the exact approved base URL. This creates a pinned bearer connector without performing a call. Not every service implements the same list or inference methods. Never approve an untrusted destination.
- **36 reference only**: missing compatible destination or different protocol. No credential form is created for these entries. Use a separately reviewed connector or a signed overlay for a confirmed compatible deployment.
- Normalization maps google → gemini, amazon-bedrock → bedrock, google-vertex → vertex and alibaba → qwen. It preserves native model IDs and uses the stable provider ID for joins. Metadata for local/installed models may differ from public listings. No executable scripts, request overrides, API key variable names or auth headers are accepted from public updates.
- Public refresh is owner-only; it never adds an authorized destination. It uses a fixed HTTPS endpoint, a 24 MiB response cap, validates IDs and shape, rejects missing providers, global loss over 10% or per-provider loss over 25%, and atomically replaces a profile-local cache. A major upstream removal requires a reviewed release. The cache is disposable and independent from encrypted account data. Existing approval is not reapplied to another destination.

## Change a previously approved base URL (0.4.1)

In the persistent panel, select a compatible provider you approved, such as ClinePass. **Edit endpoint** remains next to **Add API key**. Built-in, signed and reference-only providers are not editable here. Only an owner may change or reconfirm a destination.

1. Compare the **Provider base URL** against the service's official documentation. Use the base path, not the full operation URL. Keep the address unchanged to reconfirm, edit it to replace it, or choose **Restore original URL** to fill in the bundled address. Restoration still requires confirmation.
2. Enter the whole address again. A different confirmation or a stale previous URL is rejected. HTTPS, a public DNS name and the default port are required. Omit credentials, query, fragment and path traversal. The host is normalized to lowercase; a trailing slash and explicit port 443 are removed. If `UAIREG_ALLOWED_ENDPOINTS` is configured, a custom replacement must match a listed URL after normalization. Reconfirming or restoring the bundled address remains available.
3. Saving is local; it does not contact the provider. A changed default applies to **new accounts only**. An existing account retains its endpoint, stored credential, status and activation. The account selector shows the old address if different. Normal key rotation keeps that address.
4. To switch a saved account, select it, click **Move account**, compare both addresses and supply a key for the new endpoint. Confirmation enables this account even if previously disabled. Its ID and model list are retained. Its credential is replaced and its version and configuration are incremented. Current checks, activations and cost estimates are invalidated for that account only. Confirm pricing, rediscover/recheck and save new activations. Historical records remain. Moving back also requires a key.

[Arabic panel](images/endpoint-ar.png) · [Edit dialog](images/endpoint-dialog-ar.png)

## CLI

~~~sh
uaireg catalog list --format json
uaireg catalog models --provider openai --limit 50 --offset 0 --format json
uaireg catalog models --query "gemini" --operation chat
uaireg catalog refresh
uaireg catalog approve --provider PROVIDER --endpoint VERIFIED_HTTPS_BASE
uaireg catalog import --connection NAME --provider PROVIDER --model MODEL_ID
~~~

Approval and import are independent actions. Repeat --model to import several exact IDs atomically into the selected connection. Importing does not send requests. A new local profile is initialized if needed for catalog commands. List responses are paginated; continue until offset + returned item count reaches total. Public metadata is searchable before registering a provider key.

To update an approved connector or independently move one account, substitute the actual URLs and version from `providers show` and `connection list` in the same profile. Never include an API key in the URL or command line.

~~~sh
uaireg catalog endpoint --provider PROVIDER --expected-endpoint CURRENT_BASE --endpoint NEW_BASE --confirm-endpoint NEW_BASE
uaireg connection rebind NAME --endpoint NEW_BASE --account-version NUMBER --key-prompt
~~~

## HTTP / Python

| REST, under /v1 | Python | Action |
|---|---|---|
| GET /catalog | r.catalog() | Source, timestamp, totals, provider inventory and connection states |
| GET /catalog/models?provider=openai&q=gpt&limit=25&offset=0 | r.catalog_models("openai", query="gpt", limit=25) | Exact provider or cross-provider search, optional operation, page size 1–500 |
| POST /catalog/refresh | r.refresh_catalog() | Update public data only |
| POST /catalog/{id}/approve | r.approve_provider(pid, endpoint) | Body: endpoint. Owner only |
| PUT /catalog/{id}/endpoint | r.update_endpoint(pid, url, expected_endpoint=old, confirm_endpoint=url) | Body: endpoint, expected_endpoint, confirm_endpoint. Owner only. Same address reconfirms. |
| POST /connections/{id}/rebind | r.rebind_endpoint(name, url, version, key) | Body: endpoint, version, api_key. Owner only. The current approved URL and account version must match. |
| POST /connections/{id}/catalog | r.import_models(connection, provider, ids) | Body: provider, model_ids; authorized operator only |

Application authorization is required. The pre-existing providers resource now also includes metadata-only entries with adapter=catalog and auth.type=unconfigured. They cannot be used to save a key. Use catalog for connection readiness and targets for account-specific evidence. The Python HTTP clients expose catalog() and catalog_models(**filters) using the same REST names. [OpenAPI](../contracts/v1/openapi.json) · [Model schema](../contracts/v1/catalog-model.schema.json).

## Source and attribution

[Models.dev v1 API](https://models.dev/api.json?type=all) · [published field definitions](https://github.com/anomalyco/models.dev#api). Source license: MIT, copyright (c) 2025 models.dev. [Full notice](../uaireg/models-dev.LICENSE.txt). The source license applies to the bundled upstream data, not this project's original software. Estimates use USD per million tokens when provided; no automated conversion into policy limits.

## بالعربية

الدليل متاح قبل إضافة مفاتيح المزوّدين. ابحث في القائمة ثم افتح النموذج لعرض بياناته. يُحدِّث «تحديث الدليل» البيانات العامة فقط، ويُستخدم «جلب فقط» بعد ربط حساب للحصول على النماذج المتاحة له. عند طلب مراجعة عنوان، قارنه بالوثائق الرسمية للمزوّد أولاً. لا تُعامل الإدراجات على أنها إثبات اتصال أو صلاحية استخدام. لا تتلقى صفحة المحاكاة مفاتيح مزوّدين حقيقيين؛ شغّل Start-UAIREG.cmd للإدارة الدائمة.
