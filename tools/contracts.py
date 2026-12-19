"""Regenerate the independent v1 JSON and OpenAPI contracts."""

import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from uaireg import Registry
from uaireg.api import Invoke, create_app
from uaireg.contracts import CatalogModel, Failure, Provider, RuntimeModel, RuntimeResult
from uaireg.registry import BUILTINS
from uaireg.types import Check, Policy, Save


def generate():
    with TemporaryDirectory() as tmp:
        r = Registry(tmp)
        api = create_app({secrets.token_hex(32): r})
        docs = {
            "openapi.json": api.openapi(),
            "examples/catalog-model.json": r.catalog_models("openai", limit=1)["items"][0],
        }
    for name, cls in [
        ("check", Check),
        ("activation", Save),
        ("invoke", Invoke),
        ("model", RuntimeModel),
        ("result", RuntimeResult),
        ("provider", Provider),
        ("catalog-model", CatalogModel),
        ("error", Failure),
        ("policy", Policy),
    ]:
        docs[name + ".schema.json"] = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            **cls.model_json_schema(),
        }
    docs["examples/check.json"] = {
        "mode": "both",
        "scope": {"type": "selected", "target_ids": ["t01", "t03"]},
        "operation": "chat",
        "limits": {"max_requests": 6, "budget_usd": "0.10", "concurrency": 2},
        "dry_run": False,
    }
    docs["examples/activation.json"] = {
        "revision": 0,
        "changes": [
            {
                "target_id": "t01",
                "operation": "chat",
                "enabled": True,
                "app": "portal",
                "channel": "chat",
                "default": True,
            }
        ],
    }
    docs["examples/invoke.json"] = {
        "app": "portal",
        "channel": "chat",
        "operation": "chat",
        "text": "Hello",
    }
    docs["examples/model.json"] = {
        "app": "portal",
        "channel": "chat",
        "operation": "chat",
        "model": "demo-chat",
        "target_id": "t01",
        "default": True,
    }
    del docs["examples/model.json"]["app"]
    docs["examples/result.json"] = {
        "target_id": "t01",
        "operation": "chat",
        "output": "Mock: Hello",
        "trace_id": "tr_01",
    }
    docs["examples/provider.json"] = BUILTINS["openai"]
    docs["examples/error.json"] = {"error": {"code": "NO_ACTIVE_MODEL", "trace_id": "tr_02"}}
    docs["examples/policy.json"] = {
        "budget_usd": "0.00",
        "max_requests": 100,
        "ttl": 86400,
        "prices": {},
    }
    return docs


if __name__ == "__main__":
    for name, doc in generate().items():
        dest = Path("contracts/v1") / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n")
