"""One console entry point. No value-bearing key argument; argparse errors are sanitized."""

import argparse
import getpass
import json
import os
import sys
import warnings
from datetime import datetime
from pathlib import Path

from filelock import FileLock

from .checks import BLOCK_COST
from .core import Registry
from .demo import demo
from .storage import atomic, check_path, data_home, dumps, private
from .types import VERSION, Error, Name, parse, require

AR = {
    "providers": "المزوّدون",
    "models": "النماذج",
    "model_count": "عدد النماذج",
    "display_name": "الاسم المعروض",
    "context": "السياق",
    "output_limit": "حدّ الإخراج",
    "ready": "جاهز للربط",
    "review": "موافقة مطلوبة",
    "reference": "للعرض",
    "integration": "الربط",
    "INVALID_SESSION": "اختر كلمة مرور من 12 إلى 256 محرفاً",
    "provider_id": "معرّف المزوّد",
    "adapter": "الموصل",
    "model": "النموذج",
    "embeddings": "التضمينات",
    "vision": "تحليل الصور",
    "text": "النص",
    "groups": "المجموعات",
    "last_success": "آخر نجاح",
    "latency_ms": "الزمن بالمللي ثانية",
    "expires": "انتهاء الصلاحية",
    "unknown_prices": "أسعار مجهولة",
    "rechecked_and_reapproved": "أُعيد الفحص والتفعيل",
    "INVALID_OPTIONS": "تحقّق من حقول المزوّد",
    "SCOPE_REQUIRED": "حدّد نطاقاً واحداً",
    "STORAGE_MISMATCH": "محرك التخزين غير مطابق",
    "PROFILE_EXISTS": "الملف موجود مسبقاً",
    "SERVICE_TOKEN_REQUIRED": "اضبط رمز الخدمة",
    "REVISION_CONFLICT": "تغيّرت الإعدادات، أعد القراءة",
    "DUPLICATE_CONNECTION": "اسم الاتصال مستخدم",
    "NO_ACTIVE_MODEL": "لا يوجد نموذج متاح",
    "INTERACTIVE_REQUIRED": "يتطلب إدخالاً تفاعلياً",
    "UNKNOWN_TARGET": "نموذج غير معروف",
    "KEY_NOT_ALLOWED": "لا يتطلب المزوّد مفتاحاً",
    "UNKNOWN_PROVIDER": "مزود غير معروف",
    "connection": "الاتصال",
    "target_id": "المعرّف",
    "operation": "العملية",
    "connect": "الاتصال بالنموذج",
    "use": "الاستخدام",
    "system": "النظام",
    "chat": "الدردشة",
    "default": "الافتراضي",
    "last": "آخر فحص",
    "reason": "السبب",
    "usable": "متاح",
    "reachable": "ناجح",
    "denied": "مرفوض",
    "quota_exhausted": "نفدت الحصة",
    "not_checked": "لم يُفحص",
    "disabled": "معطّل",
    "enabled": "مفعّل",
    "expired": "منتهي الصلاحية",
    "skipped": "متخطّى",
    "stage": "المرحلة",
    "status": "الحالة",
    "provider": "المزوّد",
    "name": "الاسم",
    "has_key": "يوجد مفتاح",
    "state": "الحالة",
    "active": "نشط",
    "FORBIDDEN": "صلاحيات غير كافية",
    "INVALID_INPUT": "مدخل غير صالح",
    "KEY_REQUIRED": "المفتاح مطلوب",
    "PROTECTION_UNAVAILABLE": "حماية المفاتيح غير متاحة",
    "EMPTY_SCOPE": "النطاق فارغ",
    "quota": "الحصة",
    "latency": "الزمن",
    "targets": "النماذج",
    "True": "نعم",
    "False": "لا",
    "price_unknown": "تكلفة مجهولة",
    "connect_required": "افحص الاتصال أولاً",
    "auth_failed": "رُفض الاعتماد",
    "metadata_denied": "رُفضت قراءة التعريف",
    "rate_limited": "تقييد المعدل",
    "pending": "قيد الانتظار",
    "unknown": "غير معروف",
    "system_error": "خطأ داخلي أو خطأ تخزين",
    "PROFILE_REQUIRED": "هيّئ الملف أولاً",
    "choose_operation": "اختر العملية",
    "simulation": "محاكاة محلية",
    "both": "المرحلتان",
    "run": "الدفعة",
}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Error("INVALID_INPUT")


def arguments(argv):
    global_parser = Parser(add_help=False, allow_abbrev=False)
    global_parser.add_argument("--profile")
    global_parser.add_argument("--storage", choices=("file", "sqlite"))
    global_parser.add_argument("--path")
    global_parser.add_argument("--lang", choices=("en", "ar"))
    global_parser.add_argument("--format", choices=("json", "table"), default="table")
    global_parser.add_argument("--non-interactive", action="store_true")
    global_parser.add_argument("--version", action="version", version=VERSION)
    g, argv = global_parser.parse_known_args(argv)
    p = Parser(
        prog="uaireg",
        allow_abbrev=False,
        description="سجل مزوّدي ونماذج الذكاء الاصطناعي"
        if g.lang == "ar"
        else "Universal AI Provider & Model Registry",
        epilog="Global: --profile NAME --storage sqlite|file --path PATH --format json|table --lang en|ar --non-interactive --version",
    )
    commands = p.add_subparsers(dest="cmd", required=True)

    def sub(name, actions=None):
        q = commands.add_parser(name, allow_abbrev=False)
        if actions:
            q.add_argument("action", choices=actions.split())
        return q

    def scope(q, required=True):
        sel = q.add_mutually_exclusive_group(required=required)
        sel.add_argument("--all", action="store_true")
        sel.add_argument("--group")
        sel.add_argument("--selected")
        sel.add_argument("--model")

    def limits(q):
        q.add_argument("--budget-usd")
        for key in ("max-requests", "max-tokens", "timeout", "concurrency", "max-media"):
            q.add_argument("--" + key, type=int)
        q.add_argument("--dry-run", action="store_true")

    sub("init")
    sub("profile", "use").add_argument("name")
    q = sub("demo")
    q.add_argument("--panel", action="store_true")
    q.add_argument("--port", type=int, default=8787)
    sub("gateway").add_argument("--port", type=int, default=8787)
    sub("serve").add_argument("--port", type=int, default=8787)
    sub("panel").add_argument("--port", type=int, default=8788)
    q = sub("catalog", "list models refresh approve endpoint import")
    q.add_argument("--provider")
    q.add_argument("--query", default="")
    q.add_argument("--operation")
    q.add_argument("--offset", type=int, default=0)
    q.add_argument("--limit", type=int, default=50)
    q.add_argument("--endpoint")
    q.add_argument("--expected-endpoint")
    q.add_argument("--confirm-endpoint")
    q.add_argument("--connection")
    q.add_argument("--model", action="append")
    q = sub("providers", "list show update rollback")
    q.add_argument("name", nargs="?")
    q.add_argument("--signature")
    q = sub("connection", "list add rotate rebind disable delete test")
    q.add_argument("--endpoint")
    q.add_argument("--account-version", type=int)
    q.add_argument("name", nargs="?")
    q.add_argument("--provider")
    q.add_argument("--option", action="append", default=[])
    keys = q.add_mutually_exclusive_group()
    keys.add_argument("--key-stdin", action="store_true")
    keys.add_argument("--key-prompt", action="store_true")
    keys.add_argument("--secret-ref")
    q = sub("models", "discover list manual status active enable disable default")
    scope(q, False)
    limits(q)
    q.add_argument("--connection")
    q.add_argument("--operation", default="auto")
    q.add_argument("--then-check", choices=["both", "connect", "use"])
    q.add_argument("--app")
    q.add_argument("--channel", choices=["chat", "system", "both"])
    q.add_argument("--default", action="store_true")
    q.add_argument("--revision", type=int)
    q = sub("preference", "favorite later")
    q.add_argument("target")
    q.add_argument("state", choices=("on", "off"))
    q = sub("group", "list create edit delete")
    q.add_argument("name", nargs="?")
    q.add_argument("--selected")
    q.add_argument("--filter", action="append")
    q = sub("check", "both connect use")
    scope(q)
    limits(q)
    q.add_argument("--operation", default="auto")
    q.add_argument("--idempotency-key")
    q = sub("runs", "list show cancel resume retry")
    q.add_argument("name", nargs="?")
    q.add_argument("--failed-only", action="store_true")
    limits(q)
    q = sub("config", "export")
    q.add_argument("--redacted", action="store_true", required=True)
    q.add_argument("--output", required=True)
    q = sub("policy", "show set")
    q.add_argument("--input")
    sub("snapshot", "backup restore").add_argument("file")
    q = sub("storage", "migrate")
    q.add_argument("--to", choices=["sqlite", "file"], required=True)
    q.add_argument("--destination", required=True)
    sub("audit", "list")
    for name in ("invoke", "chat"):
        q = sub(name)
        q.add_argument("--app", required=True)
        q.add_argument("--channel", default="chat")
        q.add_argument("--operation", default="chat")
        q.add_argument("--model")
        q.add_argument("--confirm", action="store_true", required=True)
    return p.parse_args(argv, namespace=g)


def registry(a):
    root = private(data_home())
    index = root / "profiles.json"
    check_path(index)
    check_path(root / "profiles.lock")
    with FileLock(str(root / "profiles.lock"), mode=0o600):
        cfg = json.loads(index.read_text("utf-8")) if index.exists() else {"profiles": {}}
        profile = a.name if a.cmd == "profile" else a.profile or cfg.get("current", "campus")
        parse(Name, profile)
        record = cfg["profiles"].get(profile)
        created = record is None
        if a.cmd == "init" or (a.cmd in ("panel", "catalog") and not record):
            require(not record, "PROFILE_EXISTS")
            engine = a.storage or "sqlite"
            folder = Path(a.path).absolute() if a.path else root / "profiles" / profile
            if folder.name == "settings.json" and engine == "file":
                folder = folder.parent
            record = dict(storage=engine, folder=str(folder), language=a.lang or "en")
            cfg["profiles"][profile] = record
        require(record, "PROFILE_REQUIRED")
        require(not a.storage or a.storage == record["storage"], "STORAGE_MISMATCH")
        if a.path and a.cmd != "init":
            path = Path(a.path).absolute()
            require(
                path == Path(record["folder"])
                or (path.name == "settings.json" and path.parent == Path(record["folder"])),
                "PATH_MISMATCH",
            )
        a.lang = a.lang or record["language"]
        trust = os.getenv("UAIREG_REGISTRY_TRUST")
        r = Registry(
            profile=profile,
            **record,
            allowed_endpoints=os.getenv("UAIREG_ALLOWED_ENDPOINTS", "").split(","),
            trust=bytes.fromhex(trust) if trust else None,
        )
        if a.cmd in ("init", "panel", "profile", "storage") or (a.cmd == "catalog" and created):
            if a.cmd == "storage":
                r.migrate(a.destination, a.to)
                record.update(folder=str(Path(a.destination).absolute()), storage=a.to)
            cfg["current"] = profile
            atomic(index, dumps(cfg).encode())
        return r, record


def selected(a):
    if a.all:
        return {"type": "all"}
    if a.group:
        return {"type": "group", "group_id": a.group}
    if a.selected:
        return {"type": "selected", "target_ids": a.selected.split(",")}
    if a.model:
        return {"type": "model", "target_id": a.model}
    raise Error("SCOPE_REQUIRED")


def limits(a):
    return {
        k: v
        for k, v in vars(a).items()
        if k in ("budget_usd", "max_requests", "max_tokens", "max_media", "timeout", "concurrency")
        and v is not None
    }


def credential(a):
    if a.key_stdin:
        require(not sys.stdin.isatty(), "PROTECTED_STDIN_REQUIRED")
        return sys.stdin.readline(4098).rstrip("\r\n")
    if a.key_prompt:
        require(not a.non_interactive and sys.stdin.isatty(), "INTERACTIVE_REQUIRED")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            return getpass.getpass("المفتاح: " if a.lang == "ar" else "API key: ")
    return None


def dispatch(a):
    cmd = a.cmd
    act = getattr(a, "action", None)
    if cmd == "demo":
        return demo(a.storage or "sqlite", a.lang or "en", a.panel, a.port)
    r, record = registry(a)
    if cmd in ("init", "profile", "storage"):
        return {"profile": r.profile, **record}
    if cmd == "catalog":
        if act == "list":
            return r.catalog()
        if act == "models":
            return r.catalog_models(a.provider, a.query, a.operation, a.offset, a.limit)
        if act == "refresh":
            return r.refresh_catalog()
        require(a.provider)
        if act == "approve":
            return r.approve_provider(a.provider, a.endpoint)
        if act == "endpoint":
            require(a.endpoint and a.expected_endpoint and a.confirm_endpoint)
            return r.update_endpoint(
                a.provider,
                a.endpoint,
                expected_endpoint=a.expected_endpoint,
                confirm_endpoint=a.confirm_endpoint,
            )
        require(a.model and a.connection)
        return r.import_models(a.connection, a.provider, a.model)
    if cmd == "panel":
        from .api import serve

        require(not a.non_interactive and sys.stdin.isatty(), "INTERACTIVE_REQUIRED")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            secret = getpass.getpass(
                "اختر كلمة مرور مؤقتة للوحة (12 حرفاً على الأقل، وليست مفتاح الشركة): "
                if a.lang == "ar"
                else "Choose a temporary panel password (12+ characters, not a provider key): "
            )
        require(12 <= len(secret) <= 256, "INVALID_SESSION")
        r.language = a.lang
        return serve(r, a.port, session_password=secret)
    if cmd in ("serve", "gateway"):
        r.language = a.lang
        from .api import serve

        return serve(r, a.port, runtime_only=cmd == "gateway")
    if cmd == "providers":
        if act == "list":
            return r.providers()
        if act == "rollback":
            return r.update(rollback=True)
        require(a.name)
        if act == "show":
            return r.providers(a.name)
        require(a.signature)
        return r.update(Path(a.name).read_bytes(), Path(a.signature).read_bytes())
    if cmd == "connection":
        if act == "list":
            return r.connections()
        require(a.name)
        if act == "rebind":
            require(a.endpoint and a.account_version and (a.key_prompt or a.key_stdin))
            return r.rebind_endpoint(a.name, a.endpoint, a.account_version, credential(a))
        if act in ("add", "rotate"):
            options = dict(item.split("=", 1) for item in a.option)
            params = dict(
                key=credential(a),
                secret_ref=a.secret_ref,
                options=options or None,
                expected_endpoint=a.endpoint,
            )
            c = r.add(a.name, a.provider, **params) if act == "add" else r.rotate(a.name, **params)
            return {"name": c["name"], "has_key": c["has_key"], "state": c["state"]}
        if act == "test":
            return r.test(a.name)
        return r.disable(a.name, act == "delete")
    if cmd == "check":
        return r.check(
            mode=act,
            scope=selected(a),
            operation=a.operation,
            limits=limits(a),
            dry_run=a.dry_run,
            idempotency=a.idempotency_key,
        )
    if cmd == "models":
        if act == "discover":
            require(
                a.connection
                and not (a.model or a.selected or a.group)
                and (not a.then_check or a.all)
            )
            return r.discover(
                a.connection,
                then_check=a.then_check,
                operation=a.operation,
                limits=limits(a),
                dry_run=a.dry_run,
            )
        if act == "manual":
            return r.manual(a.connection, a.model, a.operation)
        if act == "active":
            return r.active(a.app, a.channel, None if a.operation == "auto" else a.operation)
        if act in ("list", "status"):
            rows = r.targets()
            if act == "status" or a.all or a.group or a.model or a.selected:
                ids = r.select(selected(a))
                rows = [t for t in rows if t["target_id"] in ids]
            return [
                t
                for t in rows
                if not a.connection or a.connection in (t["connection_id"], t["connection"])
            ]
        ids = r.select(selected(a))
        require(a.app and a.channel and a.operation != "auto")
        changes = [
            dict(
                target_id=tid,
                app=a.app,
                channel=a.channel,
                operation=a.operation,
                enabled=act != "disable",
                default=act == "default" or a.default,
            )
            for tid in ids
        ]
        rev = a.revision if a.revision is not None else r.activations()["revision"]
        return r.save(changes, rev, a.dry_run)
    if cmd == "preference":
        return r.preference(a.target, act, a.state == "on")
    if cmd == "group":
        if act == "list":
            return r.groups()
        require(a.name)
        return r.group(
            a.name,
            selected=a.selected.split(",") if a.selected else None,
            filters=dict(i.split("=", 1) for i in a.filter) if a.filter else None,
            delete=act == "delete",
            edit=act == "edit",
        )
    if cmd == "runs":
        if act == "list":
            return r.runs()
        require(a.name)
        if act == "retry":
            require(a.failed_only and not a.dry_run)
            return r.retry(a.name, limits(a))
        return {"cancel": r.cancel, "show": r.run, "resume": r.resume}[act](a.name)
    if cmd == "snapshot":
        return r.backup(a.file) if act == "backup" else r.restore(a.file)
    if cmd == "config":
        target = Path(a.output).absolute()
        check_path(target)
        with os.fdopen(
            os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8"
        ) as f:
            f.write(dumps(r.export()))
        return {"exported": True}
    if cmd == "policy":
        if act == "show":
            return r.policy()
        require(a.input)
        return r.policy(**json.loads(Path(a.input).read_text("utf-8")))
    if cmd == "audit":
        return r.audit()
    if cmd in ("invoke", "chat"):
        require(cmd != "chat" or a.operation == "chat")
        return r.invoke(a.app, a.channel, a.operation, sys.stdin.read(8193), a.model)
    raise Error("INVALID_INPUT")


def render(result, a):
    if a.format == "json":
        print(dumps(result))
        return

    def tr(k):
        return AR.get(str(k), str(k)) if a.lang == "ar" else str(k)

    rows = result
    if isinstance(result, dict):
        if "providers" in result and "model_count" in result:
            print(
                result["provider_count"],
                tr("providers"),
                "|",
                result["model_count"],
                tr("models"),
                "|",
                result["fetched_at"],
            )
            rows = result["providers"]
        elif "items" in result and "total" in result:
            print(result["total"], tr("models"), "|", result["offset"])
            rows = result["items"]
        elif "run" in result:
            return render(result["run"], a)
        elif "results" in result:
            print(tr("run"), result["id"], result["summary"])
            rows = result["results"]
        elif "targets" in result:
            print(
                tr("simulation"), result["storage"], result["wrong_channel"], tr(result["rotation"])
            )
            rows = result["targets"]
        elif "plan" in result:
            print("USD", result["known_usd"], tr("unknown"), result["unknown_prices"])
            rows = result["plan"]
        elif not any(isinstance(v, (list, dict)) for v in result.values()):
            rows = [result]
        else:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return
    if not rows:
        print("—")
        return
    if "automatic" in rows[0]:
        rows = [
            dict(id=g["id"], name=g["label"][a.lang], category=g["category"], count=g["count"])
            for g in rows
        ]
    if "activations" in rows[0]:

        def row(t):
            active = [x for x in t["activations"] if x["effective"]]
            stamp = t["use"].get("ended")

            def apps(ch):
                return ",".join(x["app"] for x in active if x["channel"] == ch) or "—"

            return dict(
                target_id=t["target_id"],
                provider=t["provider"],
                connection=t["connection"],
                model=t["model"],
                operation=t["operation"],
                connect=t["connect"]["status"],
                use=t["use"]["status"],
                system=apps("system"),
                chat=apps("chat"),
                default=",".join(tr(x["channel"]) for x in active if x["default"]) or "—",
                last=datetime.fromisoformat(stamp).astimezone().strftime("%H:%M:%S")
                if stamp
                else "—",
                reason=t["blocked"] or "—",
                groups=",".join(t["groups"]) or "—",
                latency_ms=t["use"].get("latency_ms", "—"),
                last_success=t["use"].get("last_success") or "—",
                expires=t["use"].get("expires") or "—",
            )

        rows = [row(t) for t in rows]
    cols = [k for k, v in rows[0].items() if not isinstance(v, (dict, list))]
    if "stage" in cols:
        cols = ["target_id", "connection", "stage", "operation", "status", "reason", "latency_ms"]
    if "provider_id" in cols:
        if "model_count" in cols:
            cols = ["provider_id", "name", "model_count", "integration", "adapter"]
        elif "display_name" in cols:
            cols = ["provider_id", "model", "display_name", "operation", "context", "output_limit"]
        else:
            cols = ["provider_id", "name", "adapter", "hosting"]
    for row in [dict(zip(cols, cols, strict=True)), *rows]:
        print(" | ".join(tr(row.get(k, "—")) for k in cols))


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    lang = "ar" if "ar" in args or "--lang=ar" in args else "en"
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        a = arguments(args)
        try:
            result = dispatch(a)
        finally:
            lang = a.lang or lang
        if result is None:
            return 0
        render(result, a)
        if isinstance(result, dict):
            r = result.get("run", result)
            if result.get("reason") == "auth_failed":
                return 3
            if result.get("complete") is False or result.get("status") in (
                "metadata_denied",
                "unreachable",
                "unknown",
            ):
                return 4
            if result.get("status") == "auth_failed":
                return 3
            if "results" in r and getattr(a, "action", "") != "show":
                if r["state"] == "cancelled":
                    return 130
                tests = [x for x in r["results"] if x["stage"] == "use"] or r["results"]
                if tests and all(
                    x["reason"] in ("auth_failed", "invalid_credential", "credential_blocked")
                    for x in tests
                ):
                    return 3
                if tests and all(x["reason"] in BLOCK_COST for x in tests):
                    return 5
                if r["summary"]["success"] < r["count"]:
                    return 4
        return 0
    except KeyboardInterrupt:
        return 130
    except Error as e:
        code, status = e.code, e.status
    except (ValueError, TypeError, EOFError):
        code, status = "INVALID_INPUT", 2
    except Exception:
        code, status = "system_error", 1
    print(AR.get(code, code) if lang == "ar" else code, file=sys.stderr)
    return status
