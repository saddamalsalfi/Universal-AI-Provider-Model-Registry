"""No WAN. Reproduce a Gemini metadata success followed by a cost skip and owner approval."""

import json
import os
import secrets
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uaireg import Error, Identity, Registry
from uaireg.adapters import Reply, normalize
from uaireg.api import create_app

from .test_acceptance import change, one
from .test_interfaces import server

MODEL = "gemini-3.5-flash-lite"
OK = Reply(200, {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})


class ProbeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.master = secrets.token_bytes(32)
        wire = patch("uaireg.transport.request")
        self.send = wire.start()
        self.addCleanup(wire.stop)
        self.token = secrets.token_hex(24)
        self.r, self.tid = self.setup_profile("sqlite")

    def setup_profile(self, engine):
        r = Registry(self.root / engine, storage=engine, master=self.master)
        r.add("gemini", "gemini", "fixture-test-key")
        tid = r.manual("gemini", MODEL, "chat")["target_id"]
        self.send.return_value = Reply(200, {"name": "models/" + MODEL})
        r.check(mode="connect", scope=one(tid))
        self.send.reset_mock()
        self.send.return_value = OK
        return r, tid

    def approved(self, r, tid, mode="use"):
        req = {"mode": mode, "scope": one(tid)}
        offer = r.check(**req, dry_run=True)["approval_offer"]
        amount = offer["estimate_usd"]
        return req | {
            "limits": {"budget_usd": amount},
            "approval": {"estimate_usd": amount, "plan_id": offer["plan_id"]},
        }

    def test_reproduce_and_activate(self):
        for r, tid in [(self.r, self.tid), self.setup_profile("file")]:
            self.send.reset_mock()
            policy = r.policy()
            run = r.check(mode="use", scope=one(tid), limits={"budget_usd": "1"})
            self.assertEqual(run["results"][-1]["reason"], "price_unknown")
            self.assertEqual(r.targets()[0]["last_skips"]["chat"]["reason"], "price_unknown")
            with self.assertRaises(Error):
                r.save([change(tid)], 0)
            args = self.approved(r, tid)
            self.assertEqual(args["limits"]["budget_usd"], "0.000060")
            self.send.assert_not_called()
            good = r.check(**args, idempotency="test")
            self.assertEqual(good["reserved_usd"], "0.000060")
            self.assertEqual(good["results"][-1]["status"], "usable")
            self.assertFalse(r.targets()[0]["last_skips"])
            self.assertFalse(r.active("portal", "chat"))
            r.save([change(tid)], 0)
            self.assertEqual(r.active("portal", "chat")[0]["target_id"], tid)
            self.assertEqual(r.policy(), policy)
            self.assertEqual(r.check(**args, idempotency="test")["id"], good["id"])
            r.check(mode="use", scope=one(tid))
            self.assertEqual(r.targets()[0]["use"]["status"], "usable")
            self.assertTrue(r.active("portal", "chat"))
            self.send.assert_called_once()
            method, url, _, data, _ = self.send.call_args.args
            self.assertEqual(method, "POST")
            self.assertTrue(url.endswith("/models/" + MODEL + ":generateContent"))
            self.assertEqual(json.loads(data)["generationConfig"]["maxOutputTokens"], 16)

    def test_scope_limits_and_roles(self):
        r = self.r
        args = self.approved(r, self.tid)
        other = Registry(
            self.root / "sqlite",
            master=self.master,
            identity=Identity(actor="other", roles={"operator"}),
        )
        self.assertIsNone(
            other.check(mode="use", scope=one(self.tid), dry_run=True)["approval_offer"]
        )
        with self.assertRaisesRegex(Error, "FORBIDDEN"):
            other.check(**args, idempotency="test")
        with self.assertRaisesRegex(Error, "INVALID_APPROVAL"):
            r.check(**args)
        with self.assertRaises(Error):
            r.check(
                **(args | {"approval": args["approval"] | {"estimate_usd": "0"}}), idempotency="test"
            )
        tid = r.manual("gemini", "other-chat", "chat")["target_id"]
        for scope in (one(tid), {"type": "all"}):
            with self.assertRaisesRegex(Error, "PLAN_CONFLICT"):
                r.check(**(args | {"scope": scope}), idempotency="test")
        r.policy(budget_usd="0.00001")
        with self.assertRaisesRegex(Error, "PLAN_CONFLICT"):
            r.check(**args, idempotency="test")
        with self.assertRaisesRegex(Error, "budget_exceeded"):
            r.check(**self.approved(r, self.tid), idempotency="test")
        self.send.assert_not_called()

    def test_policy_recheck_and_retry(self):
        r = self.r
        args = self.approved(r, self.tid)
        queued = r.check(**args, idempotency="first", defer=True)
        r.policy(max_tokens=8)
        run = r.resume(queued["id"])
        self.assertEqual(run["results"][0]["reason"], "approval_expired")
        with self.assertRaisesRegex(Error, "NEW_APPROVAL_REQUIRED"):
            r.retry(run["id"])
        self.send.assert_not_called()
        self.send.return_value = Reply(403, {})
        run = r.check(**self.approved(r, self.tid), idempotency="second")
        self.assertEqual(run["results"][0]["reason"], "denied")
        with self.assertRaisesRegex(Error, "BLOCKED_denied"):
            r.save([change(self.tid)], 0)
        self.send.assert_called_once()

    def test_unpriced_and_both(self):
        r = self.r
        second = r.manual("gemini", "unlisted", "chat")["target_id"]
        preview = r.check(mode="use", scope=one(second), dry_run=True)
        self.assertEqual(preview["blocked_reason"], "connect_required")
        self.assertIsNone(preview["approval_offer"]["estimate_usd"])
        args = self.approved(r, second, "both")
        args["limits"]["budget_usd"] = args["approval"]["estimate_usd"] = "0.001"
        self.send.side_effect = [Reply(200, {"name": "models/unlisted"}), OK]
        run = r.check(**args, idempotency="two")
        self.assertEqual([x["status"] for x in run["results"]], ["reachable", "usable"])
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(run["reserved_usd"], "0.001")

    def test_gemini_requires_visible_output(self):
        reply = Reply(
            200,
            {
                "candidates": [
                    {"content": {"parts": [{"thought": True, "text": "internal"}, {"text": "OK"}]}}
                ]
            },
        )
        self.assertEqual(normalize(reply, "gemini", "chat"), ("usable", "OK"))
        reply = Reply(
            200,
            {
                "candidates": [
                    {
                        "finishReason": "MAX_TOKENS",
                        "content": {"parts": [{"thought": True, "text": "internal"}]},
                    }
                ]
            },
        )
        self.assertEqual(normalize(reply, "gemini", "chat"), ("output_limit", None))

    def test_panel_roundtrip(self):
        self.r.check(mode="use", scope=one(self.tid))
        if os.getenv("UAIREG_INTEGRATION") == "1":
            with server(self.r, self.token) as url:
                result = subprocess.run(
                    ["node", "tests/probe.mjs"],
                    text=True,
                    capture_output=True,
                    timeout=75,
                    env=os.environ | {"UAIREG_TEST_URL": url, "UAIREG_TEST_TOKEN": self.token},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("PASS", result.stdout)
        else:
            api = TestClient(
                create_app({self.token: self.r}), headers={"Authorization": "Bearer " + self.token}
            )
            data = self.approved(self.r, self.tid)
            self.assertEqual(api.post("/v1/checks", json=data).status_code, 422)
            response = api.post("/v1/checks", json=data, headers={"Idempotency-Key": "owner-once"})
            self.assertEqual(response.status_code, 202)
            self.assertEqual(
                api.put(
                    "/v1/activations", json={"changes": [change(self.tid)], "revision": 0}
                ).status_code,
                200,
            )
        self.send.assert_called_once()
        self.assertEqual(self.r.active("portal", "chat")[0]["target_id"], self.tid)
