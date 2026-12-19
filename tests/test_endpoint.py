"""Reconfirm, replace and explicitly adopt a destination; never use a live provider."""

import os
import secrets
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uaireg import Error, Identity, Registry
from uaireg.api import create_app
from uaireg.catalog import candidate
from uaireg.transport import Reply

from .test_acceptance import cli
from .test_interfaces import server

PID = "cline-pass"
OLD = candidate(PID)
NEW = "https://gateway.example.org/api/v2.1"


class EndpointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.master = secrets.token_bytes(32)
        self.r = self.open()
        self.token = secrets.token_hex(32)
        self.owner = {"Authorization": "Bearer " + self.token}

    def open(self, engine="sqlite", **kw):
        return Registry(self.root / engine, storage=engine, master=self.master, **kw)

    @staticmethod
    def change(r, url=NEW, old=OLD):
        return r.update_endpoint(PID, url, expected_endpoint=old, confirm_endpoint=url)

    def test_preserve_and_rebind(self):
        for engine in ("sqlite", "file"):
            with self.subTest(storage=engine), patch("uaireg.transport.request") as send:
                r = self.open(engine)
                r.approve_provider(PID, OLD)
                one = r.add("first", PID, "original-account-key")
                two = r.add("second", PID, "unrelated-account-key")
                tid = r.manual("first", "demo-model", "chat")["target_id"]
                r.policy(prices={"first": {"chat": "0.01"}}, budget_usd="0.1")
                send.side_effect = [
                    Reply(200, {"data": [{"id": "demo-model"}]}),
                    Reply(200, {"choices": [{"message": {"content": "OK"}}]}),
                ]
                r.check(
                    mode="both",
                    scope={"type": "model", "target_id": tid},
                    limits={"budget_usd": "0.1"},
                )
                r.save(
                    [
                        dict(
                            app="portal",
                            target_id=tid,
                            enabled=True,
                            default=True,
                            channel="chat",
                            operation="chat",
                        )
                    ],
                    r.activations()["revision"],
                )
                self.assertEqual(len(r.active("portal", "chat")), 1)
                send.reset_mock(side_effect=True)
                self.change(r, OLD)
                self.assertEqual(r.audit()[-1]["action"], "provider.reconfirm")
                self.assertCountEqual(r.connections(), [one, two])
                self.assertEqual(len(r.active("portal", "chat")), 1)
                self.assertEqual(self.change(r, NEW + "/")["endpoint"], NEW)
                r = self.open(engine)
                self.assertEqual(r.providers(PID)["discovery"]["path"], "/api/v2.1/models")
                self.assertCountEqual(r.connections(), [one, two])
                self.assertEqual(len(r.active("portal", "chat")), 1)
                self.assertEqual(
                    r.add("third", PID, "new-account-key", expected_endpoint=NEW)["endpoint"], NEW
                )
                with self.assertRaisesRegex(Error, "ENDPOINT_CONFLICT"):
                    r.add("stale", PID, "not-stored", expected_endpoint=OLD)
                with self.assertRaisesRegex(Error, "ENDPOINT_CONFLICT"):
                    r.rebind_endpoint("first", NEW, one["version"] + 1, "not-stored")
                with self.assertRaisesRegex(Error, "KEY_REQUIRED"):
                    r.rebind_endpoint("first", NEW, one["version"], "")
                self.assertEqual(len(r.active("portal", "chat")), 1)
                self.assertIn(one, r.connections())
                changed = r.rebind_endpoint("first", NEW, one["version"], "replacement-only")
                self.assertEqual(changed["config"], one["config"] + 1)
                self.assertEqual(changed["version"], one["version"] + 1)
                self.assertEqual(changed["endpoint"], NEW)
                self.assertIn(two, r.connections())
                self.assertNotIn("first", r.policy()["prices"])
                self.assertFalse(r.active("portal", "chat"))
                target = r.targets()[0]
                self.assertEqual(target["target_id"], tid)
                self.assertEqual(target["use"]["status"], "not_checked")
                self.assertFalse(target["activations"])
                self.assertNotIn("replacement-only", str(r.audit()) + str(changed))
                with self.assertRaisesRegex(Error, "ENDPOINT_CONFLICT"):
                    r.rotate("first", "not-stored", expected_endpoint=OLD)
                send.assert_not_called()
                send.return_value = Reply(200, {"data": []})
                for account, url, key in [
                    ("first", NEW, "replacement-only"),
                    ("second", OLD, "unrelated-account-key"),
                ]:
                    r.test(account)
                    self.assertEqual(send.call_args.args[1], url + "/models")
                    self.assertEqual(send.call_args.args[2]["Authorization"], "Bearer " + key)
                self.change(r, OLD, NEW)
                self.assertEqual(r.providers(PID)["endpoint"], OLD)
                self.assertIn(changed, r.connections())

    def test_reject_unapproved_malformed_and_stale(self):
        with patch("uaireg.transport.request") as send:
            with self.assertRaisesRegex(Error, "ENDPOINT_LOCKED"):
                self.change(self.r)
            self.r.approve_provider(PID, OLD)
            for value in [
                "http://example.org",
                "https://127.0.0.1/v1",
                "https://a.local/v1",
                "https://localhost",
                "https://api.example.org:8443",
                "https://key@test.example.org",
                "https://example.org/?key=x",
                "https://example.org/a/../v1",
                "https://example.org/%2e",
                "https://example.org/#x",
                "https://example.org/v1//a",
                "https://api..org",
                "https://foo.example.org/" + ("x" * 300),
            ]:
                with (
                    self.subTest(value=value),
                    self.assertRaisesRegex(Error, "UNTRUSTED_DESTINATION"),
                ):
                    self.change(self.r, value)
            with self.assertRaisesRegex(Error, "ENDPOINT_MISMATCH"):
                self.r.update_endpoint(PID, NEW, expected_endpoint=OLD, confirm_endpoint=OLD)
            restricted = self.open(allowed_endpoints=["https://other.example.org"])
            with self.assertRaisesRegex(Error, "ENDPOINT_NOT_ALLOWED"):
                self.change(restricted)
            self.assertEqual(self.r.providers(PID)["endpoint"], OLD)
            self.change(self.open(allowed_endpoints=[NEW]))
            with self.assertRaisesRegex(Error, "ENDPOINT_CONFLICT"):
                self.change(self.r, OLD)
            self.assertEqual(self.r.providers(PID)["endpoint"], NEW)
            send.assert_not_called()

    def test_api_and_role_gates(self):
        url = "/v1/catalog/" + PID + "/endpoint"
        body = dict(endpoint=NEW, expected_endpoint=OLD, confirm_endpoint=NEW)
        app = TestClient(create_app({self.token: self.r}), headers=self.owner)
        self.assertEqual(app.put(url, json=body).status_code, 403)
        self.assertEqual(app.put("/v1/catalog/openai/endpoint", json=body).status_code, 403)
        self.assertEqual(
            app.post("/v1/catalog/" + PID + "/approve", json={"endpoint": OLD}).status_code, 200
        )
        entry = next(p for p in app.get("/v1/catalog").json()["providers"] if p["provider_id"] == PID)
        self.assertEqual(entry["original_endpoint"], OLD)
        op = self.open(identity=Identity(roles={"credentials", "operator"}, actor="operations"))
        limited = TestClient(create_app({self.token: op}), headers=self.owner)
        self.assertEqual(limited.put(url, json=body).status_code, 403)
        self.assertEqual(
            TestClient(create_app({self.token: self.r}, simulation=True), headers=self.owner)
            .put(url, json=body)
            .status_code,
            403,
        )
        self.assertEqual(app.put(url, json=body | {"confirm_endpoint": OLD}).status_code, 422)
        self.assertEqual(app.put(url, json=body).status_code, 200)
        self.assertEqual(app.put(url, json=body).status_code, 409)
        with self.assertRaisesRegex(Error, "FORBIDDEN"):
            op.rebind_endpoint("any", NEW, 1, "secret")

    def test_cli(self):
        with patch.dict(os.environ, UAIREG_HOME=str(self.root / "cli"), UAIREG_ALLOWED_ENDPOINTS=""):
            self.assertEqual(cli("catalog", "approve", "--provider", PID, "--endpoint", OLD)[0], 0)
            rc, data, _ = cli(
                "catalog",
                "endpoint",
                "--provider",
                PID,
                "--expected-endpoint",
                OLD,
                "--endpoint",
                NEW,
                "--confirm-endpoint",
                NEW,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(data["endpoint"], NEW)

    if os.getenv("UAIREG_INTEGRATION") == "1":

        def test_browser(self):
            self.r.approve_provider(PID, OLD)
            self.r.add(PID, PID, "temporary-not-a-provider-key")
            self.r.disable(PID)
            with patch("uaireg.transport.request") as send, server(self.r, self.token) as url:
                subprocess.run(
                    ["node", "tests/endpoint.mjs"],
                    check=True,
                    timeout=75,
                    env=dict(
                        os.environ,
                        UAIREG_TEST_TOKEN=self.token,
                        UAIREG_TEST_URL=url,
                        OLD_ENDPOINT=OLD,
                        NEW_ENDPOINT=NEW,
                    ),
                )
                send.assert_not_called()
            account = self.r.connections()[0]
            self.assertEqual(account["state"], "active")
            self.assertEqual(account["endpoint"], NEW)
            self.assertEqual(self.r.providers(PID)["endpoint"], OLD)
