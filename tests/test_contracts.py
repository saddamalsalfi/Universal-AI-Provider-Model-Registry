import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from tools.contracts import generate
from uaireg import Error, Identity, Registry
from uaireg.adapters import normalize
from uaireg.api import create_app
from uaireg.demo import seed
from uaireg.registry import BUILTINS
from uaireg.transport import Reply


class Contracts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = os.urandom(32)
        self.r = Registry(self.root / "r", master=self.key)

    def test_examples(self):
        docs = generate()
        for name, data in docs.items():
            if name == "openapi.json":
                self.assertEqual(
                    data["paths"].keys(),
                    json.loads((Path("contracts/v1") / name).read_text("utf-8"))["paths"].keys(),
                )
                continue
            if name.endswith(".schema.json"):
                schema = json.loads((Path("contracts/v1") / name).read_text("utf-8"))
                Draft202012Validator.check_schema(schema)
                val = Draft202012Validator(schema)
                val.validate(docs["examples/" + name.split(".")[0] + ".json"])
        for provider in BUILTINS.values():
            Draft202012Validator(docs["provider.schema.json"]).validate(provider)
        self.assertEqual(len(docs["check.schema.json"]["properties"]["scope"]["oneOf"]), 4)

    def test_registry_update_snapshot(self):
        signer = Ed25519PrivateKey.generate()
        r = Registry(self.root / "r", master=self.key, trust=signer.public_key().public_bytes_raw())
        info = {
            "provider_id": "studio",
            "name": "Studio",
            "endpoint": "https://example.org/v1",
            "owner": "Test",
            "docs_url": "https://example.org",
        }
        raw = json.dumps({"version": 2, "providers": [info]}).encode()
        with self.assertRaises(Error):
            r.update(raw, os.urandom(64))
        r.update(raw, signer.sign(raw))
        r.add("a", "studio", "fixture-only")
        r.update(rollback=True)
        self.assertEqual(r.connections()[0]["endpoint"], info["endpoint"])
        with self.assertRaises(Error):
            r.providers("studio")
        with self.assertRaises(Error):
            r.update(raw, signer.sign(raw))

    def test_snapshot_does_not_resurrect_key(self):
        seed(self.r)
        self.r.backup(self.root / "snapshot")
        self.r.disable("research", delete=True)
        restored = Registry(self.root / "restored", master=self.key, storage="file")
        restored.restore(self.root / "snapshot")
        self.assertFalse(restored.connections()[0]["has_key"])
        self.assertFalse(restored.active("portal", "chat"))
        with self.assertRaises(Error):
            restored.discover("research")
        with self.assertRaises(Error):
            Registry(self.root / "bad", master=os.urandom(32)).restore(self.root / "snapshot")
        restored.rotate("research", "fresh")
        self.assertEqual(len(restored.discover("research")["target_ids"]), 4)

    def test_adapter_wire_formats(self):
        cases = [
            (
                "openai",
                "https://api.openai.com/v1/models",
                {"data": [{"id": "x"}]},
                "Authorization",
                "/chat/completions",
                {"choices": [{"message": {"content": "ok"}}]},
            ),
            (
                "gemini",
                "https://generativelanguage.googleapis.com/v1beta/models",
                {"models": [{"name": "models/x", "supportedGenerationMethods": ["generateContent"]}]},
                "x-goog-api-key",
                ":generateContent",
                {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]},
            ),
            (
                "anthropic",
                "https://api.anthropic.com/v1/models",
                {"data": [{"id": "x"}]},
                "x-api-key",
                "/messages",
                {"content": [{"text": "ok"}]},
            ),
            (
                "ollama",
                "http://127.0.0.1:11434/api/tags",
                {"models": [{"name": "x"}]},
                None,
                "/chat",
                {"done": True, "message": {"content": "ok"}},
            ),
            (
                "compatible",
                "https://host.example/v1/models",
                {"data": [{"id": "x"}]},
                "Authorization",
                "/chat/completions",
                {"choices": [{"message": {"content": "ok"}}]},
            ),
        ]
        r = Registry(
            self.root / "wire", master=self.key, allowed_endpoints=["https://host.example/v1"]
        )
        for p, url, data, hdr, path, reply in cases:
            with (
                self.subTest(provider=p),
                patch(
                    "uaireg.transport.request", side_effect=[Reply(200, data), Reply(200, reply)]
                ) as send,
            ):
                r.add(
                    p,
                    p,
                    "test-credential" if hdr else None,
                    options={"endpoint": "https://host.example/v1"} if p == "compatible" else None,
                )
                self.assertTrue(r.discover(p)["complete"])
                self.assertEqual(send.call_args.args[1], url)
                if hdr:
                    self.assertIn(hdr, send.call_args.args[2])
                with r.store.tx() as s:
                    client = r._client(s, r._connection(s, p))
                self.assertEqual(
                    normalize(client.invoke("x", "chat", "OK", 4), client.kind, "chat"),
                    ("usable", "ok"),
                )
                self.assertTrue(send.call_args.args[1].endswith(path))

    def test_authentication_isolation_and_stream(self):
        seed(self.r)
        other = Registry(self.root / "tenant", profile="lab", workspace="other", master=self.key)
        t1, t2 = "a" * 32, "b" * 32
        client = TestClient(
            create_app({t1: self.r, t2: other}), headers={"Authorization": "Bearer " + t1}
        )
        self.assertEqual(
            client.get("/v1/targets", headers={"Authorization": "Bearer " + t2}).json()["total"], 0
        )
        payload = {
            "mode": "both",
            "scope": {"type": "model", "target_id": self.r.targets()[0]["target_id"]},
        }
        with patch("uaireg.adapters.Adapter.connect") as connect:
            self.assertEqual(
                client.post(
                    "/v1/checks", json=payload, headers={"Authorization": "Bearer " + t2}
                ).status_code,
                422,
            )
            connect.assert_not_called()
        res = client.post(
            "/v1/runtime/chat",
            json={"app": "portal", "channel": "chat", "text": "مرحبا", "stream": True},
        )
        self.assertTrue(json.loads(res.text.splitlines()[-1])["done"])
        self.assertEqual(
            client.get("/v1/targets", headers={"Origin": "https://other.example"}).status_code, 403
        )
        self.assertNotIn(
            "sensitive-canary",
            client.post("/v1/connections", json={"api_key": "sensitive-canary", "name": []}).text,
        )
        self.assertEqual(
            client.get("/bootstrap", headers={"x-uaireg-panel": "1"}).json()["token"], None
        )

    def test_retained_health_and_operation_isolation(self):
        _, changes = seed(self.r)
        self.r.check(mode="both", scope={"type": "all"}, dry_run=True)
        self.r.check(mode="use", scope={"type": "all"}, limits={"max_requests": 1})
        self.assertEqual(len(self.r.active("portal", "system")), 1)
        with self.assertRaises(Error):
            self.r.save([changes[0] | {"operation": "embeddings", "channel": "system"}], 1)
        with self.assertRaises(Error):
            self.r.save([changes[0], changes[0] | {"target_id": self.r.targets()[2]["target_id"]}], 1)
        self.assertEqual(self.r.activations()["revision"], 1)

    def test_paths(self):
        with self.assertRaises(Error):
            Registry(self.root / ".." / "out")
        with self.assertRaises(Error):
            Registry(self.root / "r", storage="file")
        with self.assertRaises(Error):
            Registry(self.root / "r", profile="other")
        with self.assertRaises(Error):
            Registry(self.root / "r", identity=Identity()).connections()

    def test_api_roles(self):
        seed(self.r)
        for role in ("operator", "credentials", "audit", "admin", "runtime"):
            restricted = Registry(
                self.root / "r",
                identity=Identity(actor="user", roles={role}, apps={"portal"}),
                master=self.key,
            )
            with self.assertRaises(Error):
                restricted.policy(ttl=10)
            if role != "admin":
                with self.assertRaises(Error):
                    restricted.save([], 1)
            if role != "credentials":
                with self.assertRaises(Error):
                    restricted.disable("research")
            if role != "operator":
                with self.assertRaises(Error):
                    restricted.check(mode="both", scope={"type": "all"})
            if role != "runtime":
                with self.assertRaises(Error):
                    restricted.invoke("portal", "chat", "chat", "hello")
            if role != "audit":
                with self.assertRaises(Error):
                    restricted.export()

    def test_locale(self):
        catalog = json.loads(Path("uaireg/panel/locale.json").read_text("utf-8"))
        self.assertEqual(catalog["en"].keys(), catalog["ar"].keys())
