"""Read-only smart groups projected from one registry snapshot; no network or seeding jobs."""

import hashlib
import re

from .types import Name, parse, require

# IDs are language-independent. Empty fixed groups are part of the directory too.
DEFAULTS = (
    ("personal.favorite", "Favorites", "المفضلة"),
    ("personal.later", "Saved for later", "المحفوظة لوقت لاحق"),
    ("active.ready", "Available now", "متاحة للاستخدام الآن"),
    ("active.system", "Active in System", "مفعّلة في النظام"),
    ("active.chat", "Active in Chat", "مفعّلة في الدردشة"),
    ("active.any", "All active models", "كل النماذج المفعّلة"),
    ("active.unassigned", "Available, not active", "متاحة وغير مفعّلة"),
    ("active.default", "Channel defaults", "افتراضيات القنوات"),
    ("connection.reachable", "Connected now", "متصلة حالياً"),
    ("connection.provider", "Provider access only", "اتصال بالمزوّد فقط"),
    ("connection.unchecked", "Connection not checked", "لم يُفحص الاتصال"),
    ("connection.unavailable", "Failed or expired", "اتصال متعذّر أو منتهٍ"),
    ("type.text", "Text & chat", "توليد النصوص والدردشة"),
    ("type.code", "Code specialists", "البرمجة وتوليد الكود"),
    ("type.image", "Image generation", "توليد الصور"),
    ("type.video", "Video generation", "توليد الفيديو"),
    ("type.audio", "Speech & audio", "توليد الصوت والكلام"),
    ("type.transcription", "Speech to text", "تحويل الصوت إلى نص"),
    ("type.vision", "Image understanding", "فهم الصور"),
    ("type.embeddings", "Embeddings", "التضمينات"),
    ("type.live", "Live conversations", "المحادثة المباشرة"),
    ("type.translation", "Translation", "الترجمة"),
    ("type.research", "Research & search", "البحث والاستقصاء"),
    ("type.music", "Music generation", "توليد الموسيقى"),
    ("type.other", "Other or unclassified", "أخرى أو غير مصنّفة"),
    ("price.free", "Free in catalog", "مجانية حسب الدليل"),
    ("price.paid", "Paid in catalog", "مدفوعة حسب الدليل"),
    ("price.unknown", "Price unknown", "غير محددة السعر"),
    ("capability.reasoning", "Reasoning", "الاستدلال"),
    ("capability.tools", "Tool calling", "استدعاء الأدوات"),
    ("capability.multimodal", "Multimodal input", "مدخلات متعددة الوسائط"),
    ("capability.long", "Long context · 128K+", "سياق طويل · ‎128K+"),
    ("capability.local", "Local hosting", "الاستضافة المحلية"),
    ("health.unchecked", "Usability not tested", "لم يُختبر الاستخدام"),
    ("health.attention", "Needs attention", "تحتاج إلى مراجعة"),
    ("health.expired", "Expired checks", "فحوص منتهية الصلاحية"),
    ("health.limits", "Rate or quota limited", "قيود المعدل أو الحصة"),
    ("health.cost", "Awaiting cost approval", "تنتظر اعتماد التكلفة"),
)
CODE = re.compile(
    r"(?:^|[^a-z0-9])(?:code|coder|coding|codex|codestral|devstral|starcoder|codegemma|codegen|codeqwen|codellama|codegeex|codewhisperer)(?=$|[^a-z]|v[0-9])",
    re.I,
)


def model_types(row):
    """Discovery's generateContent alone does not imply a text-producing model."""
    op = row["operation"]
    inputs, outputs = set(row["inputs"]), set(row["outputs"])
    name = " ".join(str(row.get(k) or "") for k in ("model", "display_name", "family")).lower()
    found = set()
    if op in {"audio", "video", "image", "transcription", "vision", "embeddings"}:
        found.add(op)
    found.update(outputs & {"audio", "video", "image"})
    if "image" in inputs and "text" in outputs:
        found.add("vision")
    if re.search(r"\b(?:tts|text-to-speech|native-audio)\b", name):
        found.add("audio")
    if re.search(r"\b(?:transcribe|transcription|whisper)\b", name):
        found.add("transcription")
    if re.search(r"\b(?:veo|sora)(?:\b|[0-9])", name):
        found.add("video")
    if re.search(r"\b(?:imagen|dall-e)(?:\b|[0-9])", name):
        found.add("image")
    if re.search(r"\b(?:live|realtime|real-time|native-audio)\b", name):
        found.add("live")
    if re.search(r"\b(?:translation|translate|translator)\b", name):
        found.add("translation")
    if op == "search" or re.search(r"\b(?:research|search)\b", name):
        found.add("research")
    if re.search(r"\b(?:lyria|music)\b", name):
        found.update({"music", "audio"})
    if CODE.search(name):
        found.add("code")
    if op in ("text", "chat", "reasoning", "structured", "tools", "stream") and not (
        found & {"transcription", "embeddings", "music"}
        or (found & {"audio", "video", "image"} and ("text" not in outputs or outputs == {"text"}))
    ):
        found.add("text")
    return found or {"other"}


def pricing(row):
    # Account permissions and policy estimates are not tariff data.
    rates = row.get("price") or (row.get("catalog") or {}).get("cost") or {}
    fields = ("input",) if row["operation"] == "embeddings" else ("input", "output")
    amounts = [rates.get(k) for k in fields]
    if any(isinstance(n, (int, float)) and n > 0 for n in amounts):
        return "paid"
    return "free" if all(n == 0 for n in amounts) else "unknown"


def dynamic_id(category, raw):
    candidate = "auto." + category + "." + raw
    if len(candidate) <= 80 and re.fullmatch(r"[a-zA-Z0-9_.-]+", candidate):
        return candidate
    return "auto." + category + "." + hashlib.sha256(raw.encode()).hexdigest()[:24]


class SmartGroups:
    def preference(self, target_id, kind, enabled):
        """A personal bookmark is not a channel default or an activation."""
        self._allow("admin", "operator")
        parse(Name, target_id)
        require(kind in ("favorite", "later") and type(enabled) is bool)
        with self.store.tx() as s:
            target = s["targets"].get(target_id)
            require(
                target and s["connections"][target["connection_id"]]["state"] != "deleted",
                "UNKNOWN_TARGET",
            )
            prefs = (
                s["profile"].setdefault("model_preferences", {}).setdefault(self.identity.actor, {})
            )
            flags = prefs.setdefault(target_id, {})
            if enabled:
                flags[kind] = True
            else:
                flags.pop(kind, None)
                if not flags:
                    del prefs[target_id]
            return {"target_id": target_id, "kind": kind, "enabled": enabled}

    def _group_directory(self, s, rows):
        custom = s["groups"]
        built = {}
        taken = set(custom)
        by_id = {r["target_id"]: r for r in rows}
        prefs = s["profile"].get("model_preferences", {}).get(self.identity.actor, {})

        def register(key, category, en, ar):
            if key not in built:
                # A saved group from an older release always retains its original ID.
                name = key
                suffix = 1
                while name in taken:
                    name = key[:68] + "." + str(suffix)
                    suffix += 1
                taken.add(name)
                built[key] = dict(
                    id=name,
                    key=key,
                    automatic=True,
                    category=category,
                    label={"en": en, "ar": ar},
                    count=0,
                    selected=None,
                    filters=None,
                )
            return key

        for slug, en, ar in DEFAULTS:
            register("auto." + slug, slug.split(".")[0], en, ar)

        buckets = {}
        for cid, c in s["connections"].items():
            if c["state"] == "deleted":
                continue
            provider = c["definition"]
            keys = []
            for category, raw, title in (
                ("company", provider["owner"].casefold(), provider["owner"]),
                ("provider", c["provider"], provider["name"]),
                ("account", cid, c["name"]),
            ):
                keys.append(register(dynamic_id(category, raw), category, title, title))
            buckets[cid] = keys
        for row in rows:
            tid = row["target_id"]
            c = s["connections"][row["connection_id"]]
            flags = prefs.get(tid, {})
            row["preferences"] = {k: bool(flags.get(k)) for k in ("favorite", "later")}
            row["groups"] = []
            keys = set(buckets[c["id"]])

            def add(slug, bucket=keys):
                bucket.add("auto." + slug)

            for k, enabled in row["preferences"].items():
                if enabled:
                    add("personal." + k)
            for kind in model_types(row):
                add("type." + kind)
            add("price." + pricing(row))
            connect = row["connect"]
            use = row["use"]
            fresh = self._current(s, connect)
            if fresh and connect["status"] == "reachable":
                add("connection.reachable")
            elif fresh and connect["status"] == "provider_only":
                add("connection.provider")
            elif c["state"] == "active" and connect["status"] == "not_checked":
                add("connection.unchecked")
            else:
                add("connection.unavailable")

            active = [a for a in row["activations"] if a["effective"]]
            if active:
                add("active.any")
                for a in active:
                    add("active." + a["channel"])
                    if a["default"]:
                        add("active.default")
            if not row["blocked"] or active:
                add("active.ready")
                if not active:
                    add("active.unassigned")

            cap = (row.get("catalog") or {}).get("capabilities") or {}
            if cap.get("reasoning") or row["operation"] == "reasoning":
                add("capability.reasoning")
            if cap.get("tool_call") or row["capabilities"].get("tools") == "supported":
                add("capability.tools")
            if len(set(row["inputs"])) > 1:
                add("capability.multimodal")
            if (row.get("context") or 0) >= 128000:
                add("capability.long")
            if c["definition"]["hosting"] == "local":
                add("capability.local")
            skip = row["last_skips"].get(row["operation"])
            if use["status"] == "not_checked":
                add("health.unchecked")
            if row["blocked"] and (
                row["blocked"] != "not_checked" or skip or "auto.connection.unavailable" in keys
            ):
                add("health.attention")
            if c["state"] == "active" and (
                (connect.get("expires") and not fresh)
                or (use.get("expires") and not self._current(s, use))
            ):
                add("health.expired")
            if any(
                e["status"] in ("rate_limited", "quota_exhausted") and self._current(s, e)
                for e in (connect, use)
            ):
                add("health.limits")
            if skip and skip["reason"] in (
                "price_unknown",
                "price_changed",
                "budget_exceeded",
                "approval_expired",
            ):
                add("health.cost")
            for key in sorted(keys):
                record = built[key]
                record["count"] += 1
                row["groups"].append(record["id"])

        groups = list(built.values())
        for group in custom.values():
            ids = [tid for tid in self._members(s, group) if tid in by_id]
            for tid in ids:
                by_id[tid]["groups"].append(group["id"])
            groups.append(
                group
                | dict(
                    automatic=False,
                    category="custom",
                    count=len(ids),
                    label={"ar": group["id"], "en": group["id"]},
                )
            )
        return groups
