"""Build deterministic, credential-free download archives from checked-in bridge source."""

import hashlib
import json
import secrets
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from uaireg import Registry, __version__
from uaireg.api import create_app

OUT = Path("uaireg/kits")
SOURCE = Path("sdk/bridges")


def build():
    OUT.mkdir(exist_ok=True)
    entries = []

    def kit(ident, name, tech, files, notes, level="bridge"):
        folder = "uaireg-" + ident + "/"
        info = f"""# {name} · UAIREG {__version__}

[UAIREG](https://github.com/saddamalsalfi/Universal-AI-Provider-Model-Registry) · [Saddam Al-Slfi](https://github.com/saddamalsalfi) · [MIT](LICENSE)

{notes}

Use the application key **only on the server**. Configure UAIREG_URL (the origin, no /v1), UAIREG_APP_ID and UAIREG_API_KEY in the server's secret manager. Use HTTPS unless testing on loopback. Authorize each signed-in host user before calling this library. Do not use the panel password, provider key or owner token. Do not blindly retry a paid POST. Models must be assigned and active for the same app and channel. A chat call without a target requires a starred default, a known estimate and sufficient budget. All frameworks require site-specific installation and acceptance testing.

## العربية

اضبط عنوان الخدمة ومعرّف التطبيق ومفتاح التطبيق في الخادم، وليس في المتصفح أو الهاتف. فعّل نموذجاً للتطبيق نفسه وحدّد الافتراضي بالنجمة. اختبر قائمة النماذج أولاً. استخدم جلسة النظام وصلاحياته لحماية نقاط الوصول. اختبر الموصل في بيئة تجريبية قبل النشر.
"""
        contents = dict(files)
        contents["LICENSE"] = Path("LICENSE")
        contents["README.md"] = info.encode()
        path = OUT / (ident + ".zip")
        with ZipFile(path, "w") as archive:
            for fn, source in sorted(contents.items()):
                data = source if isinstance(source, bytes) else Path(source).read_bytes()
                archive.writestr(ZipInfo(folder + fn), data, compress_type=ZIP_DEFLATED)
        entries.append(
            dict(
                id=ident,
                name=name,
                tech=tech,
                level=level,
                size=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
        )

    with tempfile.TemporaryDirectory() as tmp:
        schema = create_app({secrets.token_hex(32): Registry(tmp)}, runtime_only=True).openapi()
    definition = json.dumps(schema, indent=2).encode()
    Path("contracts/v1/runtime.openapi.json").write_bytes(definition)
    endpoints = [
        ("List active models", "runtime/models?app={{app}}&channel=chat", None),
        ("Chat", "runtime/chat", {"app": "{{app}}", "channel": "chat", "text": "Hello"}),
        (
            "Embeddings",
            "runtime/invoke",
            {"app": "{{app}}", "channel": "system", "operation": "embeddings", "text": "Hello"},
        ),
        ("OpenAI models", "models", None),
        (
            "OpenAI chat",
            "chat/completions",
            {"model": "default", "messages": [{"role": "user", "content": "Hello"}]},
        ),
        ("OpenAI embeddings", "embeddings", {"model": "default", "input": "Hello"}),
    ]
    postman = {
        "info": {
            "name": "UAIREG Runtime",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {
            "type": "bearer",
            "bearer": [{"key": "token", "value": "{{api_key}}", "type": "string"}],
        },
        "variable": [
            {"key": "base", "value": "http://127.0.0.1:8787"},
            {"key": "app", "value": "portal"},
        ],
        "item": [],
    }
    http = []
    for label, endpoint, body in endpoints:
        verb = "POST" if body else "GET"
        url = "{{base}}/v1/" + endpoint
        req = dict(method=verb, url=url, header=[])
        if body:
            req["body"] = {
                "mode": "raw",
                "raw": json.dumps(body),
                "options": {"raw": {"language": "json"}},
            }
            req["header"].append(dict(key="Content-Type", value="application/json"))
        postman["item"].append(dict(name=label, request=req))
        http.append(
            "### "
            + label
            + "\n"
            + verb
            + " "
            + url
            + "\nAuthorization: Bearer {{api_key}}\n"
            + ("Content-Type: application/json\n\n" + json.dumps(body) if body else "")
        )
    kit(
        "rest",
        "REST API · Postman",
        "HTTP",
        {
            "runtime.openapi.json": definition,
            "uaireg.postman_collection.json": json.dumps(postman, indent=2).encode(),
            "runtime.http": "\n\n".join(http).encode(),
        },
        "Import the OpenAPI file or Postman collection. Set base, app and a private api_key variable. Start with List active models; POSTs may incur charges.",
        "contract",
    )
    kit(
        "openai",
        "OpenAI SDK",
        "Python",
        {"client.py": SOURCE / "openai/client.py"},
        "Install the openai Python package. Use client.models() then client.chat(text, target_id). No tool calls or native streaming.",
        "client",
    )
    for key, title, guide in [
        ("python", "Python", "Use Client().models() and Client().chat(text)."),
        (
            "django",
            "Django",
            "Map views to URLs. Configure portal.use_ai and keep CSRF middleware for POST.",
        ),
        (
            "fastapi",
            "FastAPI",
            "app.include_router(router(require_authorized_user)). Supply a dependency that raises on denial.",
        ),
        (
            "flask",
            "Flask",
            "app.register_blueprint(blueprint(require_user)); pass your authenticated decorator and enforce CSRF.",
        ),
        (
            "odoo",
            "Odoo",
            "Place both files in a custom add-on, import odoo_host in __init__.py. Call env['uaireg.service'].ask(text). Restricted to system administrators.",
        ),
        (
            "erpnext",
            "ERPNext · Frappe",
            "Copy the files to a Frappe app package; use the dotted erpnext_host.ask method via authenticated POST. System Manager only.",
        ),
    ]:
        files = {
            "uaireg_client.py": SOURCE / "python/uaireg_client.py",
            "requirements.txt": b"httpx>=0.28,<1\n",
        }
        if key != "python":
            files[key + "_host.py"] = SOURCE / ("python/" + key + "_host.py")
        kit(
            key,
            title,
            "Python",
            files,
            "Install requirements.txt and your framework. " + guide,
            "client" if key == "python" else "bridge",
        )
    for key, title, file, note in [
        (
            "php",
            "PHP",
            None,
            "require Service.php. Use (new UAIREG\\Service())->models() or ->chat($text).",
        ),
        (
            "laravel",
            "Laravel",
            "LaravelProvider.php",
            "Register the service provider under UAIREG, map services.uaireg.url/key/app to environment values in config/services.php, then inject UAIREG\\Service.",
        ),
        (
            "wordpress",
            "WordPress",
            "wordpress.php",
            "Install this ZIP as a plugin. Configure server environment; admin-only REST routes /wp-json/uaireg/v1/models and /chat use WP authentication and REST nonce.",
        ),
        (
            "moodle",
            "Moodle",
            "moodle.php",
            "Require moodle.php in your local plugin after Moodle bootstrap; call local_uaireg_models or local_uaireg_chat. A valid sesskey is required for chat.",
        ),
        (
            "ojs",
            "OJS",
            "ojs.php",
            "Load ojs.php from a server plugin. Pass the current request and journal-scoped authorization callback to uaireg_journal. Enforce host CSRF on POST.",
        ),
        (
            "symfony",
            "Symfony",
            "SymfonyFactory.php",
            "Configure the SymfonyFactory::build service factory with server environment parameters; inject UAIREG\\Service.",
        ),
    ]:
        files = {"Client.php": "sdk/php/src/Client.php", "Service.php": SOURCE / "php/Service.php"}
        if file:
            files[file] = SOURCE / "php" / file
        kit(
            key,
            title,
            "PHP",
            files,
            "PHP 8.2+, curl and JSON. " + note,
            "client" if key == "php" else "bridge",
        )
    node = {f"dist/{name}": Path("sdk/typescript/dist") / name for name in ("index.js", "index.d.ts")}
    for key, title, file, note in [
        (
            "node",
            "Node.js · TypeScript",
            None,
            "Import service from service.mjs (named export). Await service().models() or service().chat(text).",
        ),
        (
            "express",
            "Express",
            "express.mjs",
            "Use express.json and mount router(authorize) under /api with your authentication middleware.",
        ),
        (
            "next",
            "Next.js",
            "next.mjs",
            "From a Node route handler, export GET and POST returned by handlers(authorize). Supply your verified session and CSRF guard.",
        ),
        (
            "nest",
            "NestJS",
            "nest.ts",
            "Register UairegService in a module. Protect all controllers with an authorization guard.",
        ),
    ]:
        files = node | {
            "service.mjs": SOURCE / "node/service.mjs",
            "package.json": b'{"private":true,"type":"module"}',
        }
        if file:
            files[file] = SOURCE / "node" / file
        kit(
            key,
            title,
            "Node.js",
            files,
            "Node 20+, ESM. " + note,
            "client" if key == "node" else "bridge",
        )
    for key, title in [("java", "Java"), ("spring", "Spring Boot"), ("kotlin", "Kotlin · JVM")]:
        files = {"io/uaireg/" + f.name: f for f in Path("sdk/jvm/src/io/uaireg").glob("*.java")}
        if key != "java":
            for f in (SOURCE / key).iterdir():
                if f.is_file():
                    files["io/uaireg/" + f.name] = f
        kit(
            key,
            title,
            "JVM",
            files,
            "Java 17+. Copy the package into the project. Use Client.models(app,channel) and Client.invoke(serializedJson). Spring adds a configuration bean; Kotlin includes an environment facade.",
            "client" if key == "java" else "bridge",
        )
    for key, title in [("dotnet", ".NET"), ("aspnet", "ASP.NET Core")]:
        files = {f.name: f for f in Path("sdk/dotnet").glob("*.cs")}
        if key == "aspnet":
            files["Services.cs"] = SOURCE / "aspnet/Services.cs"
        kit(
            key,
            title,
            "C#",
            files,
            "Add the sources to a .NET 10 project with implicit usings enabled. Use ModelsAsync / InvokeAsync. ASP.NET Core: builder.Services.AddUaireg().",
            "client" if key == "dotnet" else "bridge",
        )
    for key, title, file, note in [
        ("go", "Go", "uaireg.go", "Import the package and call Models(ctx) or Chat(ctx,text)."),
        (
            "ruby",
            "Ruby · Rails",
            "uaireg.rb",
            "require_relative 'uaireg'; use UAIREG.models or UAIREG.chat(text).",
        ),
        (
            "powershell",
            "PowerShell",
            "UAIREG.psm1",
            "Import-Module ./UAIREG.psm1; Get-UairegModels; Invoke-UairegChat -Text Hello.",
        ),
        (
            "apex",
            "Oracle APEX",
            "uaireg.sql",
            "Use a dedicated schema with restrictive ACLs and Web Credential UAIREG_RUNTIME. Set c_base and c_app; call uaireg_client.models or uaireg_client.chat(text).",
        ),
    ]:
        kit(
            key,
            title,
            {"apex": "PL/SQL"}.get(key, title.split()[0]),
            {file: SOURCE / key / file},
            note,
        )
    for key, title, file in [
        ("android", "Android", "mobile/Android.kt"),
        ("ios", "iOS", "mobile/iOS.swift"),
        ("flutter", "Flutter", "mobile/flutter.dart"),
        ("react-native", "React Native", "mobile/react-native.ts"),
        ("browser", "Browser", "web/browser.js"),
    ]:
        kit(
            key,
            title,
            "Host API",
            {Path(file).name: Path("examples") / file},
            "Host session helper only. Configure your own HTTPS host /api/chat-models and session verification. Pair with the Express or FastAPI kit. Never embed gateway credentials.",
            "host",
        )
    OUT.joinpath("index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n", "utf8", newline="\n"
    )
    return entries


if __name__ == "__main__":
    print("Built kits:", len(build()))
