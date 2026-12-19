"""Read-only provider snapshots. A signed overlay can add compatible endpoints only."""

import json
import re
from pathlib import Path
from typing import get_args

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .contracts import Provider
from .types import Error, Name, Operation, parse, require, utc

BUILTINS = {
    p["provider_id"]: Provider.model_validate(p).model_dump()
    for p in json.loads(Path(__file__).with_name("providers.json").read_text("utf-8"))
}
CAPABILITIES = get_args(Operation)
OPERATIONS = {
    "chat",
    "embeddings",
    "text",
    "vision",
    "tools",
    "structured",
    "stream",
    "transcription",
    "image",
    "audio",
    "video",
}


def providers(s):
    return BUILTINS | s["providers"] | s["profile"].get("approved_providers", {})


def configured(p, options, allowed):
    opts = dict(options or {})
    require(set(opts) <= set(p["options"]), "INVALID_OPTIONS")
    for k in p["options"]:
        if k not in ("project", "organization") or p["provider_id"] != "openai":
            require(k in opts, "OPTION_REQUIRED")
    for k, v in opts.items():
        if k == "endpoint":
            require(
                v in allowed and re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[A-Za-z0-9_-]+)*", v),
                "UNTRUSTED_DESTINATION",
                3,
            )
        else:
            require(
                isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", v),
                "INVALID_OPTIONS",
            )
    if p["provider_id"] == "bedrock":
        require(re.fullmatch("[a-z]{2}-[a-z]+-[0-9]", opts["region"]), "INVALID_REGION")
    return p["endpoint"].format(**opts) if p["endpoint"] else opts["endpoint"]


def signed_overlay(raw, sig, trust, version):
    try:
        require(len(raw) <= 100000 and trust)
        Ed25519PublicKey.from_public_bytes(trust).verify(sig, raw)
        obj = json.loads(raw)
        require(type(obj["version"]) is int and obj["version"] > version)
        overlay = {}
        for item in obj["providers"]:
            require(set(item) == {"provider_id", "name", "endpoint", "docs_url", "owner"})
            pid = parse(Name, item["provider_id"])
            require(pid not in BUILTINS and pid not in overlay)
            for k in ("endpoint", "docs_url"):
                require(re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[A-Za-z0-9_-]+)*", item[k]))
            for k in ("name", "owner"):
                require(0 < len(item[k]) < 100 and item[k].isprintable())
            overlay[pid] = (
                BUILTINS["compatible"]
                | item
                | dict(
                    options=[],
                    logo_text=item["name"],
                    source=item["docs_url"],
                    reviewed_at=utc()[:10],
                )
            )
        return obj["version"], overlay
    except Exception:
        raise Error("REGISTRY_SIGNATURE_OR_SCHEMA", 3) from None


def definition(model, op, source, info=None):
    info = info or {}
    return dict(
        model=model,
        display_name=model,
        developer=info.get("developer"),
        family=None,
        version=None,
        inputs=["text"]
        if op in ("chat", "embeddings", "text")
        else ["image", "text"]
        if op == "vision"
        else [],
        outputs=["vector"] if op == "embeddings" else ["text"] if op == "chat" else [],
        context=info.get("context"),
        output_limit=info.get("output_limit"),
        parameters=[],
        price=None,
        price_unit=None,
        currency="USD",
        price_date=None,
        release="unknown",
        retired=False,
        capabilities={k: "supported" if k == op else "unknown" for k in CAPABILITIES},
        operation=op,
        source=source,
        last_seen=utc(),
        definition_version=1,
        review=False,
    )
