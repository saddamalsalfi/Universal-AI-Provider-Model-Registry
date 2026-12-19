"""Smart groups are computed locally and must never broaden check scope."""

import base64
import os
import secrets
import subprocess
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uaireg import Error, Identity, Registry
from uaireg.api import create_app
from uaireg.demo import seed
from uaireg.groups import DEFAULTS, model_types, pricing
from uaireg.types import now

from .test_acceptance import cli
from .test_interfaces import server


def scope(slug):
    return {"type": "group", "group_id": "auto." + slug}


class GroupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.master = secrets.token_bytes(32)
        self.token = secrets.token_hex(32)
        self.r = self.registry()

    def registry(self, engine="sqlite", identity=None):
        return Registry(self.root / engine, master=self.master, storage=engine, identity=identity)

    def test_defaults_and_current_members(self):
        for engine in ("sqlite", "file"):
            r = self.registry(engine)
            self.assertEqual(len(r.groups()), len(DEFAULTS))
            self.assertTrue(all(g["automatic"] and not g["count"] for g in r.groups()))
            seed(r)
            ids = [t["target_id"] for t in r.targets()]
            expected = {
                "provider.mock": ids,
                "company.uaireg": ids,
                "connection.reachable": ids,
                "active.ready": ids[:2],
                "active.system": ids[1:2],
                "active.chat": ids[:1],
                "active.any": ids[:2],
                "active.default": ids[:2],
                "type.text": [ids[0], ids[2]],
                "health.limits": [ids[3]],
            }
            for group, members in expected.items():
                self.assertEqual(r.select(scope(group)), members)
            with patch("uaireg.checks.now", return_value=now() + timedelta(days=2)):
                self.assertEqual(r.select(scope("health.expired")), ids)
                for group in ("active.any", "active.ready", "connection.reachable"):
                    with self.assertRaisesRegex(Error, "EMPTY_SCOPE"):
                        r.select(scope(group))
            r.rotate("research", "fresh-key")
            self.assertEqual(r.select(scope("connection.unchecked")), ids)
            r.disable("research", delete=True)
            self.assertEqual(len(r.groups()), len(DEFAULTS))
            self.assertFalse(any(g["count"] for g in r.groups()))

    def test_price_type_and_capabilities(self):
        for rates, expected in [
            ({}, "unknown"),
            ({"input": 0}, "unknown"),
            ({"input": 0, "output": 0}, "free"),
            ({"input": 0, "output": 3}, "paid"),
        ]:
            self.assertEqual(pricing({"price": rates, "operation": "chat"}), expected)
        self.assertEqual(pricing({"price": {"input": 0}, "operation": "embeddings"}), "free")
        for model, expected in [
            ("gemini-4-live-translate", {"live", "translation"}),
            ("native-audio-preview", {"live", "audio"}),
            ("deep-research", {"research"}),
            ("lyria-3", {"music", "audio"}),
        ]:
            self.assertEqual(
                model_types({"model": model, "operation": "unknown", "inputs": [], "outputs": []}),
                expected,
            )
        self.assertNotIn(
            "text",
            model_types(
                {
                    "model": "gemini-preview-tts",
                    "operation": "chat",
                    "outputs": ["text"],
                    "inputs": ["text"],
                }
            ),
        )
        with patch("uaireg.transport.request") as send:
            self.r.add("gemini", "gemini", "fixture-only")
            self.r.add("studio", "gemini", "fixture-only")
            tid = self.r.manual("gemini", "gemini-3.5-flash-lite", "chat")["target_id"]
            code = self.r.manual("studio", "qwen-coder-32b", "chat")["target_id"]
            video = self.r.manual("studio", "veo-3", "video")["target_id"]
            self.assertEqual(self.r.select(scope("provider.gemini")), [tid, code, video])
            self.assertEqual(self.r.select(scope("company.google")), [tid, code, video])
            self.assertEqual(self.r.select(scope("type.code")), [code])
            self.assertEqual(self.r.select(scope("type.video")), [video])
            for slug in (
                "capability.long",
                "capability.reasoning",
                "capability.multimodal",
                "capability.tools",
                "price.paid",
            ):
                self.assertIn(tid, self.r.select(scope(slug)))
            self.assertEqual(self.r.select(scope("price.unknown")), [code, video])
            self.assertEqual(len([g for g in self.r.groups() if g["category"] == "account"]), 2)
            send.assert_not_called()

    def test_preferences_persist_without_changing_activation(self):
        for engine in ("sqlite", "file"):
            r = self.registry(engine)
            seed(r)
            before = r.activations()
            tid = before["targets"][0]["target_id"]
            r.preference(tid, "favorite", True)
            r.preference(tid, "later", True)
            self.assertEqual(self.registry(engine).select(scope("personal.favorite")), [tid])
            other = self.registry(engine, Identity(actor="operator2", roles={"operator"}))
            with self.assertRaisesRegex(Error, "EMPTY_SCOPE"):
                other.select(scope("personal.later"))
            self.assertFalse(other.targets()[0]["preferences"]["favorite"])
            with self.assertRaisesRegex(Error, "FORBIDDEN"):
                self.registry(engine, Identity(actor="auditor", roles={"audit"})).preference(
                    tid, "favorite", True
                )
            self.assertEqual(r.activations()["revision"], before["revision"])
            self.assertEqual(r.targets()[0]["activations"], before["targets"][0]["activations"])
            r.preference(tid, "favorite", False)
            self.assertEqual(r.select(scope("personal.later")), [tid])
            with self.assertRaisesRegex(Error, "EMPTY_SCOPE"):
                r.select(scope("personal.favorite"))

    def test_frozen_scope_and_custom_groups(self):
        self.r.add("test", "mock", "fixture-only")
        ids = self.r.discover("test")["target_ids"]
        self.r.group("custom", selected=ids[:1])
        for options in ({}, {"edit": True}, {"delete": True}):
            with self.assertRaisesRegex(Error, "AUTOMATIC_GROUP"):
                self.r.group("auto.type.text", selected=ids[:1], **options)
        self.assertEqual(self.r.select({"type": "group", "group_id": "custom"}), ids[:1])
        chosen = scope("personal.favorite")
        with self.assertRaisesRegex(Error, "EMPTY_SCOPE"):
            self.r.check(mode="connect", scope=chosen)
        self.r.preference(ids[0], "favorite", True)
        chosen["expected"] = ids[:1]
        frozen = self.r.check(mode="connect", scope=chosen, defer=True)
        self.r.preference(ids[1], "favorite", True)
        with self.assertRaisesRegex(Error, "GROUP_CHANGED"):
            self.r.check(mode="connect", scope=chosen)
        result = self.r.resume(frozen["id"])
        self.assertEqual([x["target_id"] for x in result["results"]], ids[:1])
        with self.r.store.tx() as s:
            s["groups"]["auto.type.text"] = {
                "id": "auto.type.text",
                "selected": ids[1:2],
                "filters": None,
            }
        groups = self.r.groups()
        self.assertEqual(len(set(g["id"] for g in groups)), len(groups))
        self.assertEqual(self.r.select(scope("type.text")), ids[1:2])

    def test_cli_and_rest(self):
        seed(self.r)
        api = TestClient(
            create_app({self.token: self.r}), headers={"Authorization": "Bearer " + self.token}
        )
        directory = api.get("/v1/groups").json()
        self.assertEqual(directory, api.get("/v1/activations").json()["groups"])
        target = self.r.targets()[0]["target_id"]
        route = "/v1/targets/" + target + "/preferences"
        self.assertEqual(api.put(route, json={"kind": "later", "enabled": True}).status_code, 200)
        self.assertEqual(api.put(route, json={"kind": "later", "enabled": "false"}).status_code, 422)
        self.assertEqual(api.delete("/v1/groups/auto.price.free").status_code, 403)
        self.assertEqual(self.r.select(scope("personal.later")), [target])
        with patch.dict(
            os.environ,
            UAIREG_HOME=str(self.root / "cli"),
            UAIREG_MASTER_KEY=base64.b64encode(self.master).decode(),
        ):
            self.assertEqual(cli("init")[0], 0)
            self.assertEqual(
                cli("connection", "add", "x", "--provider", "mock", "--key-stdin", secret="test-key")[
                    0
                ],
                0,
            )
            tid = cli("models", "discover", "--connection", "x")[1]["target_ids"][0]
            self.assertEqual(cli("preference", "favorite", tid, "on")[0], 0)
            gs = cli("group", "list")[1]
            self.assertEqual(next(g["count"] for g in gs if g["id"] == "auto.personal.favorite"), 1)

    def test_group_browser(self):
        seed(self.r)
        for pid in ("gemini", "openai", "anthropic"):
            self.r.add(pid, pid, "fixture-only")
        for pid, models in {
            "gemini": ["gemini-3.5-flash-lite", "veo-3", "gemini-2.5-flash-preview-tts"],
            "openai": ["gpt-5.4", "codex-mini"],
            "anthropic": ["claude-sonnet"],
        }.items():
            for model in models:
                self.r.manual(pid, model, "chat")
        if os.getenv("UAIREG_INTEGRATION") == "1":
            with server(self.r, self.token) as url:
                run = subprocess.run(
                    ["node", "tests/groups.mjs"],
                    capture_output=True,
                    text=True,
                    timeout=80,
                    env=os.environ | {"UAIREG_TEST_URL": url, "UAIREG_TEST_TOKEN": self.token},
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn("Groups: PASS", run.stdout)
        self.assertEqual(len(self.r.select(scope("provider.gemini"))), 3)
