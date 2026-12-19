# Integration matrix

**0.4.0:** Start with the [Integration Center](integration-center.md) · [العربية](integration-center.ar.md) · [32 kits](../uaireg/kits/index.json) · [REST / Postman](../uaireg/kits/rest.zip). The new downloads use `UAIREG_API_KEY` and `UAIREG_APP_ID` on the server. The older examples below may use `UAIREG_TOKEN` instead; supply a scoped **application** bearer to them and match the example's app ID. Never reuse an owner token.

## Standalone SDKs and earlier examples

**Package** means source/build artifacts here, not a public registry publication. **HTTP** means an integration recipe, not native certification. **Planned** means no delivered host plugin. Tested means exercised against this local service and the mock adapter on Windows 11, not a vendor. Install and test commands are in [verification](verification.md).

| Platform | Level | Entry point and verification |
|---|---|---|
| Python 3.14.6 | package, tested | [Embedded](../examples/python/local.py), sync and async SDK; direct registry and CLI. Pass Registry(folder, profile=..., storage=...) for a custom CLI profile |
| FastAPI 0.168.3 / Django | HTTP recipes; FastAPI service tested | [FastAPI router](../examples/python/fastapi_router.py) inject host access control, [Django view](../examples/python/django_view.py) use host permission. Host deployments not tested |
| PHP 8.4.13 | Composer package, tested | [PHP](../examples/php/plain.php), PHP ≥8.2 with curl and JSON. Tested class directly; no package publication |
| Laravel / WordPress | [Container provider](../uaireg/kits/laravel.zip) and [WordPress plugin source](../uaireg/kits/wordpress.zip); untested on hosts | [Laravel](../examples/php/laravel.php), [WordPress](../examples/php/wordpress.php); configure server secrets, register host capabilities and REST nonce. [WordPress permission API](https://developer.wordpress.org/reference/functions/current_user_can/) |
| Moodle / OJS | [Moodle helper](../uaireg/kits/moodle.zip) and [OJS callback](../uaireg/kits/ojs.zip); host installation required | [Moodle](../examples/php/moodle.php) capability check, [OJS](../examples/php/ojs.php) journal-specific callback. This is not a registered [Moodle AI provider](https://moodledev.io/docs/apis/subsystems/ai) |
| JavaScript, TypeScript 5.9.3 / Node 22.20 | npm package, tested | [Node](../examples/web/node.mjs), [TypeScript host](../examples/web/server.ts), [browser](../examples/web/browser.js). Only server code obtains an application token |
| Java 21.0.7 / Kotlin | JVM package, Java tested | [Java](../examples/java/Example.java) compiled to Java 17 target. [Kotlin](../examples/kotlin/Server.kt) uses the JVM client; Kotlin not compiled |
| C# / .NET SDK 10.0.302 | NuGet package, tested | [Console](../examples/dotnet/Program.cs). Java and .NET list responses verified against the active target ID |
| Oracle DB / PL/SQL / APEX | HTTPS recipe; package source not tested | [APEX package](../examples/oracle/uaireg.sql) requires APEX 24.2-style Web Credentials, HTTPS wallet, locked-down ACL and authorized app session |
| Android / iOS | host HTTP examples | [Kotlin with OkHttp](../examples/mobile/Android.kt), [Swift with Foundation](../examples/mobile/iOS.swift) |
| Flutter / React Native | host HTTP examples | [Dart with package:http](../examples/mobile/flutter.dart), [TypeScript](../examples/mobile/react-native.ts) |
| Go / Rust / Ruby | HTTP examples | [Go standard library](../examples/http/models.go), [Rust reqwest](../examples/http/models.rs), [Ruby net/http](../examples/http/models.rb) |
| C / C++ / other | HTTP examples | [C](../examples/http/models.c), [C++](../examples/http/models.cpp) need libcurl. [HTTP](../examples/http/runtime.http) and [OpenAPI](../contracts/v1/openapi.json) for custom clients |
| Windows / Linux / macOS / containers | Windows tested; others CI/recipe only | [Operations](operations.md), [Dockerfile](../Dockerfile). No cross-OS install certification |

## Deployment rules

Use a fixed trusted base URL (UAIREG_URL without /v1) and a runtime-scoped bearer injected as UAIREG_TOKEN into example **server** processes. Do not copy the CLI service owner secret to these processes. Replace .example hosts at deployment. Authorize the signed-in user in the host, map it to server-controlled app/channel and pass only the permitted operation/target. Do not rely on client parameters to enforce tenancy. Browser and mobile examples use the host's /api/chat-models with a short-lived host session; never ship service or vendor keys. Configure the HTTP client not to follow redirects and use a verified certificate chain.

**Oracle:** create a dedicated Web Credential of HTTP Header type (Authorization with the service bearer), limit valid URLs to the exact HTTPS runtime prefix and grant the schema only that host:443. Configure trusted CA certificates, test expiry, wrong host and 15-second timeout in staging, and restrict EXECUTE grants. Set the correct APEX workspace context outside requests. Sources: [MAKE_REST_REQUEST](https://docs.oracle.com/en/database/oracle/apex/24.2/aeapi/MAKE_REST_REQUEST-Function.html), [Web Credentials](https://docs.oracle.com/en/database/oracle/apex/24.2/htmdb/understanding-web-credentials.html). No database was contacted.
