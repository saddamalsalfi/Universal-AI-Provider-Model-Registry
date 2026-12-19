"""Public model facts are not account entitlements, endpoint policy, or billing estimates."""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from filelock import FileLock

from . import transport
from .registry import BUILTINS, providers
from .storage import atomic, check_path, dumps
from .types import Error, Name, parse, require, utc, validate_model

SOURCE = "https://models.dev/api.json?type=all"
BUNDLE = Path(__file__).with_name("catalog.json.gz")
ALIASES = {
    "google": "gemini",
    "alibaba": "qwen",
    "amazon-bedrock": "bedrock",
    "google-vertex": "vertex",
}
MAX_BYTES = 24 * 1024 * 1024
PRIORITY = [
    "openai",
    "anthropic",
    "gemini",
    "deepseek",
    "openrouter",
    "mistral",
    "groq",
    "xai",
    "azure",
    "bedrock",
    "vertex",
    "cohere",
    "qwen",
    "huggingface",
    "nvidia",
    "togetherai",
    "fireworks-ai",
    "perplexity",
    "cerebras",
    "ollama",
    "lmstudio",
    "compatible",
]
OPERATIONS = {
    "embedding": "embeddings",
    "speech": "audio",
    "transcription": "transcription",
    "image": "image",
    "video": "video",
    "chat": "chat",
}


def _string(value, limit=240):
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def _number(value):
    if type(value) in (float, int) and 0 <= value < 10**15 and math.isfinite(value):
        return value
    return None


def _hint(url):
    if not isinstance(url, str):
        return None
    url = url.rstrip("/")
    if (
        not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]+\.[a-z]{2,}(?:/[a-zA-Z0-9_-]+)*", url)
        or len(url) > 300
        or ".." in url
    ):
        return None
    return url


def _base_url(value):
    """Validate without resolving DNS or contacting the service. Transport checks each resolved IP."""
    require(isinstance(value, str) and 0 < len(value) <= 300, "UNTRUSTED_DESTINATION", 3)
    match = re.fullmatch(r"(?i:https)://([a-zA-Z0-9.-]+)(?::443)?((?:/[a-zA-Z0-9._~-]+)*)/?", value)
    require(match, "UNTRUSTED_DESTINATION", 3)
    host, path = match.groups()
    host = host.lower()
    labels = host.split(".")
    require(
        len(host) <= 253
        and len(labels) > 1
        and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
        and re.fullmatch("[a-z]{2,63}", labels[-1])
        and labels[-1] not in {"localhost", "local", "internal", "lan", "home", "onion"}
        and not {".", ".."}.intersection(path.split("/")),
        "UNTRUSTED_DESTINATION",
        3,
    )
    return "https://" + host + path


def _model(pid, mid, item):
    require(
        isinstance(item, dict)
        and mid == item.get("id")
        and 0 < len(mid) <= 240
        and mid.isprintable(),
        "INVALID_CATALOG",
    )
    name = _string(item.get("name"))
    require(name, "INVALID_CATALOG")
    modalities = item.get("modalities", {})
    limits = item.get("limit", {})
    prices = item.get("cost", {})
    require(all(isinstance(x, dict) for x in (modalities, limits, prices)), "INVALID_CATALOG")

    def types(side):
        values = modalities.get(side, [])
        require(isinstance(values, list) and len(values) <= 32, "INVALID_CATALOG")
        return [_string(v, 32) for v in values if isinstance(v, str)]

    inputs, outputs = types("input"), types("output")
    kind = _string(item.get("type"), 32)
    op = OPERATIONS.get(kind, "unknown") if kind else ("chat" if "text" in outputs else "unknown")
    try:
        validate_model(mid)
    except Error:
        selectable = False
    else:
        selectable = True
    return dict(
        provider_id=pid,
        model=mid,
        display_name=name,
        canonical_id=_string(item.get("canonical_model_id")) or None,
        family=_string(item.get("family")) or None,
        description=_string(item.get("description"), 1200),
        operation=op,
        kind=kind or op,
        inputs=inputs,
        outputs=outputs,
        context=_number(limits.get("context")),
        input_limit=_number(limits.get("input")),
        output_limit=_number(limits.get("output")),
        capabilities={
            key: item.get(key) if type(item.get(key)) is bool else None
            for key in (
                "reasoning",
                "tool_call",
                "structured_output",
                "attachment",
                "temperature",
                "open_weights",
            )
        },
        cost={k: _number(prices.get(k)) for k in ("input", "output", "cache_read", "cache_write")},
        release_date=_string(item.get("release_date"), 32),
        updated=_string(item.get("last_updated"), 32),
        status=_string(item.get("status"), 40) or None,
        selectable=selectable,
    )


def normalize_catalog(data, *, bundle=False, stamp=None):
    """Drop executable, header, URL and provider-request overrides from the community feed."""
    require(isinstance(data, dict) and 0 < len(data) <= 2500, "INVALID_CATALOG")
    result = {}
    count = 0
    for source_id, p in data.items():
        parse(Name, source_id)
        pid = ALIASES.get(source_id, source_id)
        require(
            pid not in result
            and pid not in {"mock", "compatible", "ollama"}
            and isinstance(p, dict)
            and source_id == p.get("id"),
            "INVALID_CATALOG",
        )
        rows = p.get("models")
        require(
            isinstance(rows, dict) and rows and len(rows) <= 8000 and _string(p.get("name")),
            "INVALID_CATALOG",
        )
        count += len(rows)
        require(count <= 60000, "INVALID_CATALOG")
        item = dict(
            id=pid,
            source_id=source_id,
            name=_string(p["name"], 100),
            models={mid: _model(pid, mid, m) for mid, m in rows.items()},
        )
        # Only bundled, version-controlled hints can be considered for separate owner review.
        if bundle and p.get("npm") == "@ai-sdk/openai-compatible" and pid not in BUILTINS:
            item["candidate"] = _hint(p.get("api"))
        result[pid] = item
    return dict(
        schema=1,
        source=SOURCE,
        fetched_at=stamp or utc(),
        content_hash=hashlib.sha256(dumps(data).encode()).hexdigest(),
        model_count=count,
        providers=result,
    )


@lru_cache(maxsize=4)
def _load(path, stamp, size):
    require(size <= MAX_BYTES, "INVALID_CATALOG")
    with gzip.open(path, "rb") as f:
        raw = f.read(48 * 1024 * 1024 + 1)
    require(len(raw) <= 48 * 1024 * 1024, "INVALID_CATALOG")
    obj = json.loads(raw)
    require(
        obj.get("schema") == 1
        and obj.get("source") == SOURCE
        and isinstance(obj.get("providers"), dict),
        "INVALID_CATALOG",
    )
    return obj


def _read(path):
    stat = path.stat()
    return _load(path, stat.st_mtime_ns, stat.st_size)


def candidate(pid):
    return _read(BUNDLE)["providers"].get(pid, {}).get("candidate")


def compatible_definition(pid, endpoint):
    name = _read(BUNDLE)["providers"][pid]["name"]
    return BUILTINS["compatible"] | dict(
        provider_id=pid,
        owner=name,
        name=name,
        logo_text=name,
        endpoint=endpoint,
        options=[],
        source="owner-confirmed",
        reviewed_at=utc()[:10],
        docs_url=None,
        discovery=dict(method="GET", path=urlsplit(endpoint).path + "/models", paging="list"),
    )


def _reference(pid, p):
    return BUILTINS["compatible"] | dict(
        provider_id=pid,
        name=p["name"],
        owner=p["name"],
        logo_text=p["name"],
        endpoint=None,
        options=[],
        source=SOURCE,
        docs_url="https://models.dev/",
        adapter="catalog",
        auth=dict(type="unconfigured", fields=[]),
        connect="unconfigured",
        discovery=dict(method=None, path=None, paging="manual"),
        probes=[],
        api_version="unknown",
        reviewed_at=None,
        rate_limits="unknown",
        errors="unknown",
    )


def pack(data):
    return gzip.compress(dumps(data).encode("utf-8"), compresslevel=6, mtime=0)


class Catalog:
    def _catalog_path(self):
        path = self.store.root / ".uaireg-catalog.json.gz"
        check_path(path)
        return path

    def _snapshot(self):
        path = self._catalog_path()
        if path.is_file():
            try:
                return _read(path)
            except (Error, OSError, EOFError, ValueError, TypeError, AttributeError):
                pass
        return _read(BUNDLE)

    def _definitions(self, s):
        defs = providers(s)
        for pid, p in self._snapshot()["providers"].items():
            if pid not in defs:
                defs[pid] = _reference(pid, p)
        return defs

    def catalog(self):
        self._allow("credentials", "operator", "admin", "audit")
        snap = self._snapshot()
        with self.store.tx() as s:
            defs = providers(s)
            editable = (
                set(s["profile"].get("approved_providers", {}))
                if "owner" in self.identity.roles
                else set()
            )
        ids = (set(defs) | set(snap["providers"])) - {"mock"}
        items = []
        for pid in ids:
            definition = defs.get(pid)
            facts = snap["providers"].get(pid, {})
            models = facts.get("models", {})
            hint = None if definition else candidate(pid)
            name = definition["name"] if definition else facts["name"]
            items.append(
                dict(
                    provider_id=pid,
                    name=name,
                    source_id=facts.get("source_id"),
                    source_name=facts.get("name"),
                    model_count=len(models),
                    integration="ready" if definition else "review" if hint else "reference",
                    candidate=hint,
                    original_endpoint=candidate(pid) if pid in editable else None,
                    auth=definition["auth"]["type"] if definition else None,
                    adapter=definition["adapter"] if definition else None,
                    discovery=definition["discovery"]["paging"] if definition else None,
                )
            )
        items.sort(
            key=lambda p: (
                PRIORITY.index(p["provider_id"]) if p["provider_id"] in PRIORITY else len(PRIORITY),
                p["name"].casefold(),
                p["provider_id"],
            )
        )
        return dict(
            source=SOURCE,
            fetched_at=snap["fetched_at"],
            content_hash=snap["content_hash"],
            provider_count=len(items),
            source_count=len(snap["providers"]),
            model_count=snap["model_count"],
            ready_count=sum(p["integration"] == "ready" for p in items),
            providers=items,
        )

    def catalog_models(self, provider=None, query="", operation=None, offset=0, limit=50):
        self._allow("credentials", "operator", "admin", "audit")
        require(
            isinstance(query, str)
            and len(query) <= 200
            and isinstance(offset, int)
            and offset >= 0
            and isinstance(limit, int)
            and 1 <= limit <= 500
        )
        snap = self._snapshot()
        groups = snap["providers"]
        if provider is not None:
            if provider not in groups:
                with self.store.tx() as s:
                    require(provider in providers(s), "UNKNOWN_PROVIDER")
            groups = {provider: groups.get(provider, {"models": {}})}
        needle = query.strip().casefold()
        matches = []
        for p in groups.values():
            for row in p["models"].values():
                if operation and operation != row["operation"]:
                    continue
                if (
                    needle
                    and needle
                    not in " ".join(
                        [
                            row["model"],
                            row["display_name"],
                            row["family"] or "",
                            row["provider_id"],
                            p["name"],
                        ]
                    ).casefold()
                ):
                    continue
                matches.append(row)
        matches.sort(
            key=lambda x: (
                x["status"] == "deprecated",
                x["display_name"].casefold(),
                x["provider_id"],
                x["model"],
            )
        )
        return dict(
            items=copy.deepcopy(matches[offset : offset + limit]),
            total=len(matches),
            offset=offset,
            limit=limit,
            fetched_at=snap["fetched_at"],
        )

    def refresh_catalog(self):
        self._allow()
        dest = self._catalog_path()
        lock = dest.with_suffix(".lock")
        check_path(lock)
        try:
            with FileLock(str(lock), timeout=1, mode=0o600):
                previous = self._snapshot()
                reply = transport.request("GET", SOURCE, {}, None, 25, max_bytes=MAX_BYTES)
                require(reply.code == 200, "CATALOG_UNAVAILABLE", 4)
                new = normalize_catalog(reply.body)
                require(
                    new["model_count"] >= previous["model_count"] * 0.90
                    and new["providers"].keys() >= previous["providers"].keys(),
                    "CATALOG_INCOMPLETE",
                    4,
                )
                for pid, p in previous["providers"].items():
                    require(
                        len(new["providers"][pid]["models"]) >= len(p["models"]) * 0.75,
                        "CATALOG_INCOMPLETE",
                        4,
                    )
                atomic(dest, pack(new))
                _load.cache_clear()
        except Error:
            raise
        except Exception:
            raise Error("CATALOG_UNAVAILABLE", 4) from None
        with self.store.tx() as s:
            self._audit(s, "catalog.refresh", new["content_hash"])
        return self.catalog()

    def approve_provider(self, provider, endpoint):
        """Owner action, not a side effect of catalog refresh. No request or secret here."""
        self._allow()
        pinned = candidate(provider)
        require(
            pinned and endpoint == pinned and endpoint == _hint(endpoint), "UNTRUSTED_DESTINATION", 3
        )
        with self.store.tx() as s:
            require(provider not in providers(s), "DUPLICATE_PROVIDER")
            definition = compatible_definition(provider, pinned)
            s["profile"].setdefault("approved_providers", {})[provider] = definition
            self._audit(s, "provider.approve", provider, pinned)
            return copy.deepcopy(definition)

    def update_endpoint(self, provider, endpoint, *, expected_endpoint, confirm_endpoint):
        """Explicitly re-pin the provider default. Never redirect a saved account."""
        self._allow()
        parse(Name, provider)
        require(
            isinstance(endpoint, str) and endpoint and confirm_endpoint == endpoint,
            "ENDPOINT_MISMATCH",
        )
        with self.store.tx() as s:
            approved = s["profile"].get("approved_providers", {})
            current = approved.get(provider)
            require(
                current
                and current["adapter"] == "compatible"
                and current["source"] == "owner-confirmed"
                and provider not in BUILTINS
                and provider not in s["providers"],
                "ENDPOINT_LOCKED",
                3,
            )
            old = current["endpoint"]
            require(old == expected_endpoint, "ENDPOINT_CONFLICT", 3)
            original = candidate(provider)
            url = _base_url(endpoint)
            permitted = self.allowed - {""}
            require(
                not permitted or url in permitted or url in (original, old), "ENDPOINT_NOT_ALLOWED", 3
            )
            definition = current | dict(
                endpoint=url,
                reviewed_at=utc()[:10],
                discovery=dict(method="GET", path=urlsplit(url).path + "/models", paging="list"),
            )
            approved[provider] = definition
            self._audit(
                s,
                "provider.reconfirm" if old == url else "provider.endpoint",
                provider,
                url if old == url else old + " -> " + url,
            )
            return copy.deepcopy(definition)

    def import_models(self, connection, provider, model_ids):
        self._allow("operator")
        require(
            isinstance(model_ids, list)
            and 1 <= len(model_ids) <= 500
            and all(isinstance(k, str) for k in model_ids)
        )
        facts = self._snapshot()["providers"].get(provider, {}).get("models", {})
        rows = []
        for mid in dict.fromkeys(model_ids):
            require(mid in facts and facts[mid]["selectable"], "UNKNOWN_CATALOG_MODEL")
            rows.append((mid, facts[mid]["operation"], {}))
        with self.store.tx() as s:
            c = self._connection(s, connection)
            require(c["provider"] == provider, "PROVIDER_MISMATCH")
            ids = self._merge(s, c, rows, "catalog")
            self._audit(s, "catalog.import", c["id"], str(len(ids)))
            return {"target_ids": ids}

    def _enrich(self, t, meta, info):
        if not meta:
            return
        for field in ("display_name", "family", "inputs", "outputs", "release_date"):
            if meta[field]:
                t[field] = meta[field]
        for field in ("context", "output_limit"):
            if info.get(field) or meta[field]:
                t[field] = info.get(field) or meta[field]
        if t["operation"] == "unknown" and meta["operation"] != "unknown":
            t["operation"] = meta["operation"]
        t["catalog"] = {
            "source": SOURCE,
            "updated": meta["updated"],
            "status": meta["status"],
            "cost": meta["cost"],
            "capabilities": meta["capabilities"],
        }
        # Public costs never fund probes or change account evidence.
        t["price"] = meta["cost"] if meta["cost"]["input"] is not None else None
        t["price_unit"] = "per_million_tokens" if t["price"] else None
        t["price_date"] = meta["updated"] or None
