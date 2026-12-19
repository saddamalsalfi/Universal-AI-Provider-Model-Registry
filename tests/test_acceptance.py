"""Acceptance IDs correspond to docs/verification.md. Deterministic, no WAN requests."""

from __future__ import annotations

import base64
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from uaireg import Error, Identity, Registry
from uaireg.adapters import Adapter, Reply, clean_output, normalize
from uaireg.api import create_app
from uaireg.cli import main
from uaireg.demo import seed
from uaireg.transport import request
from uaireg.types import now

ALL = {"type": "all"}


def one(i):
    return {"type": "model", "target_id": i}


def change(t, channel="chat"):
    return {
        "target_id": t,
        "app": "portal",
        "channel": channel,
        "operation": "chat",
        "enabled": True,
        "default": True,
    }


def cli(*args, secret=""):
    out, err = StringIO(), StringIO()
    with patch("sys.stdin", StringIO(secret)), redirect_stdout(out), redirect_stderr(err):
        rc = main([*args, "--format", "json", "--non-interactive"])
    return rc, json.loads(out.getvalue() or "null"), err.getvalue()


class Cases:
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.master = os.urandom(32)
        env = patch.dict(
            os.environ,
            UAIREG_HOME=str(self.root / "home"),
            UAIREG_MASTER_KEY=base64.b64encode(self.master).decode(),
        )
        env.start()
        self.addCleanup(env.stop)
        self.r = self.reopen()
        self.secret = "fixture-canary-7533224"

    def reopen(self, **kwargs):
        return Registry(self.root / "profile", storage=self.engine, master=self.master, **kwargs)

    def ready(self):
        self.r.add("research", "mock", self.secret)
        return self.r.discover("research")["target_ids"]

    def test_T01_accounts(self):
        a = self.ready()[0]
        self.r.add("blocked", "mock", "reject")
        b = self.r.manual("blocked", "demo-chat", "chat")["target_id"]
        self.assertNotEqual(a, b)
        run = self.r.check(mode="both", scope=ALL)
        self.assertTrue(
            any(x["target_id"] == b and x["status"] == "auth_failed" for x in run["results"])
        )
        self.r.save([change(a)], self.r.activations()["revision"])
        self.assertEqual([row["target_id"] for row in self.r.active("portal", "chat")], [a])
        with self.assertRaises(Error):
            self.r.save([change(b)], self.r.activations()["revision"])

    def test_T02_incomplete_pagination(self):
        seed(self.r)
        pages = [
            (Reply(200, {}), [("demo-chat", "chat", {})], "2"),
            (Reply(200, {}), [("demo-chat", "chat", {})], "3"),
            (Reply(0, {}), [], None),
        ]
        with patch.object(Adapter, "page", side_effect=pages) as calls:
            report = self.r.discover("research", then_check="both")
            self.assertEqual(calls.call_count, 3)
        self.assertFalse(report["complete"])
        self.assertEqual(len(report["target_ids"]), 1)
        self.assertNotIn("run", report)
        self.assertEqual(len(self.r.targets()), 4)
        self.assertEqual(len(self.r.active("portal", "system")), 1)

    def test_T03_denied(self):
        ids = self.ready()
        run = self.r.check(mode="both", scope=one(ids[2]))
        self.assertEqual([x["status"] for x in run["results"]], ["reachable", "denied"])
        with self.assertRaises(Error):
            self.r.save([change(ids[2])], 0)

    def test_T04_manual(self):
        self.r.add("research", "mock", "restricted")
        self.assertFalse(self.r.discover("research")["complete"])
        self.r.manual("research", "demo-chat", "chat")
        run = self.r.check(mode="both", scope=ALL)
        self.assertEqual([x["status"] for x in run["results"]], ["metadata_denied", "usable"])
        self.assertEqual(self.r.targets()[0]["connect"]["evidence"], "inference")

    def test_T05_scope_matrix_python_cli_rest(self):
        self.assertEqual(
            cli(
                "init",
                "--profile",
                "campus",
                "--path",
                str(self.root / "profile"),
                "--storage",
                self.engine,
            )[0],
            0,
        )
        ids = self.ready()
        self.r.group("g", selected=ids[:2])
        token = "a" * 32
        client = TestClient(create_app({token: self.r}), headers={"Authorization": "Bearer " + token})
        paths = [
            (ALL, ["--all"], ids),
            ({"type": "group", "group_id": "g"}, ["--group", "g"], ids[:2]),
            (
                {"type": "selected", "target_ids": [ids[2], ids[0], ids[2]]},
                ["--selected", ",".join([ids[2], ids[0], ids[2]])],
                [ids[2], ids[0]],
            ),
            (one(ids[0]), ["--model", ids[0]], [ids[0]]),
        ]
        original_connect, original_use = Adapter.connect, Adapter.invoke
        models = {t["target_id"]: t["model"] for t in self.r.targets()}
        for interface in ("python", "cli", "rest"):
            for mode in ("connect", "use", "both"):
                for scope, flags, expected in paths:
                    with (
                        self.subTest(interface=interface, mode=mode, scope=scope["type"]),
                        patch.object(
                            Adapter, "connect", autospec=True, side_effect=original_connect
                        ) as conn,
                        patch.object(
                            Adapter, "invoke", autospec=True, side_effect=original_use
                        ) as inv,
                    ):
                        if interface == "python":
                            run = self.r.check(mode=mode, scope=scope)
                        elif interface == "cli":
                            status, run, err = cli("check", mode, *flags)
                            self.assertIn(status, (0, 4), err)
                        else:
                            res = client.post("/v1/checks", json={"scope": scope, "mode": mode})
                            self.assertEqual(res.status_code, 202, res.text)
                            run = client.get("/v1/checks/" + res.json()["id"]).json()
                        self.assertEqual([row["target_id"] for row in run["plan"]], expected)
                        for stage, spy in (("connect", conn), ("use", inv)):
                            self.assertEqual(
                                [call.args[1] for call in spy.call_args_list],
                                [models[i] for i in expected] if mode in (stage, "both") else [],
                            )

    def test_T06_reject_scope(self):
        self.ready()
        self.r.group("empty", selected=[])
        with patch.object(Adapter, "connect") as send:
            for invalid in (
                one("foreign"),
                {"type": "all", "target_id": "x"},
                {"type": "group", "group_id": "empty"},
                {"type": "selected", "target_ids": []},
            ):
                with self.assertRaises(Error):
                    self.r.check(mode="both", scope=invalid)
            self.assertEqual(cli("check", "connect", "--all", "--model", "t")[0], 2)
            send.assert_not_called()

    def test_T07_probe_contract(self):
        self.r.add("test", "mock", self.secret)
        for m, op in (
            ("demo-embed", "embeddings"),
            ("demo-chat", "chat"),
            ("pending-video", "video"),
            ("embedded-error", "chat"),
        ):
            self.r.manual("test", m, op)
        run = self.r.check(mode="both", scope=ALL)
        self.assertEqual(
            [x["status"] for x in run["results"][4:]], ["usable", "usable", "pending", "unknown"]
        )
        self.assertFalse(clean_output("embeddings", [float("nan")]))
        self.assertFalse(clean_output("embeddings", [0.2], 2))
        self.assertNotEqual(normalize(Reply(200, {"done": False}), "ollama", "chat")[0], "usable")

    def test_T08_limits(self):
        self.r.add("a", "mock", self.secret)
        for m in ("demo-vision", "rate-limit", "timeout"):
            self.r.manual("a", m, "chat")
        run = self.r.check(mode="both", scope=ALL)
        self.assertEqual(
            [x["status"] for x in run["results"][3:]],
            ["quota_exhausted", "rate_limited", "temporary_error"],
        )
        self.assertEqual(run["requests"], 6)
        self.assertEqual(run["results"][-1]["reason"], "ambiguous")
        self.r.add("remote", "openai", self.secret)
        tid = self.r.manual("remote", "chat-1", "chat")["target_id"]
        with (
            patch.object(Adapter, "connect", return_value=(Reply(200, {}), "reachable")),
            patch.object(Adapter, "invoke") as send,
        ):
            self.assertEqual(
                self.r.check(mode="both", scope=one(tid))["results"][-1]["reason"], "price_unknown"
            )
            self.r.policy(prices={"remote": {"chat": "0.02"}}, budget_usd="0.01")
            self.assertEqual(
                self.r.check(mode="use", scope=one(tid), limits={"budget_usd": "10"})["results"][-1][
                    "reason"
                ],
                "budget_exceeded",
            )
            send.assert_not_called()

    def test_T09_restart(self):
        _, changes = seed(self.r)
        with patch.object(Adapter, "invoke") as send:
            other = self.reopen()
            self.assertEqual(other.active("portal", "chat")[0]["target_id"], changes[0]["target_id"])
            send.assert_not_called()

    def test_T10_rotate_inflight_and_duplicate(self):
        tid = self.ready()[0]

        def rotate(*args):
            self.reopen().rotate("research", "replacement")
            return Reply(200, {"output": "OK"})

        with patch.object(Adapter, "invoke", side_effect=rotate) as send:
            spec = dict(mode="both", scope=one(tid), idempotency="unique")
            run = self.r.check(**spec)
            self.assertTrue(run["results"][-1]["stale"])
            self.assertEqual(self.r.check(**spec)["id"], run["id"])
            self.assertEqual(send.call_count, 1)
            with self.assertRaises(Error):
                self.r.check(**(spec | {"mode": "use"}))
        self.assertEqual(self.r.targets()[0]["use"]["status"], "not_checked")

    def test_T11_runtime(self):
        _, changes = seed(self.r)
        with self.assertRaisesRegex(Error, "NO_ACTIVE_MODEL"):
            self.r.invoke("portal", "system", "chat", "x", changes[0]["target_id"])
        with self.assertRaisesRegex(Error, "NO_ACTIVE_MODEL"):
            self.r.invoke("portal", "chat", "chat", "x", self.r.targets()[2]["target_id"])
        with self.assertRaises(Error):
            self.r.save([changes[1] | {"channel": "both"}], 1)
        self.assertEqual(self.r.activations()["revision"], 1)

    def test_T12_atomic_defaults_and_write_fault(self):
        self.r.add("a", "mock", self.secret)
        ids = [self.r.manual("a", m, "chat")["target_id"] for m in ("m1", "m2")]
        self.r.check(mode="both", scope=ALL)

        def commit(tid):
            try:
                self.r.save([change(tid)], 0)
            except Error as exc:
                return exc.code
            return "ok"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(commit, ids), ["ok", "REVISION_CONFLICT"])
        self.assertEqual(sum(a["default"] for a in self.r.active("portal", "chat")), 1)
        if self.engine == "file":
            before = self.r.store.path.read_bytes()
            with patch("uaireg.storage.os.replace", side_effect=OSError), self.assertRaises(OSError):
                self.r.disable("a")
            self.assertEqual(self.r.store.path.read_bytes(), before)

    def test_T13_cancel_and_resume(self):
        ids = self.ready()
        run = self.r.check(mode="both", scope=ALL, defer=True)

        def cancel(model):
            self.r.cancel(run["id"])
            return Reply(200, {}), "reachable"

        with patch.object(Adapter, "connect", side_effect=cancel):
            self.assertEqual(self.r.resume(run["id"])["state"], "cancelled")
        completed = self.r.resume(run["id"])
        self.assertEqual(len(completed["results"]), 8)
        self.assertEqual(completed["requests"], 8)
        retry = self.r.retry(run["id"])
        self.assertEqual([x["target_id"] for x in retry["plan"]], ids[2:])

    def test_T14_canary(self):
        self.ready()
        self.r.check(mode="both", scope=ALL)
        for obj in (self.r.export(), self.r.audit(), self.r.connections(), self.r.runs()):
            self.assertNotIn(self.secret, json.dumps(obj))
        for path in self.r.store.root.iterdir():
            if path.is_file():
                self.assertNotIn(self.secret.encode(), path.read_bytes())
        unavailable = Registry(self.root / "unavailable", storage=self.engine, master=b"")
        with self.assertRaisesRegex(Error, "PROTECTION_UNAVAILABLE"):
            unavailable.add("a", "mock", self.secret)
        self.assertFalse(unavailable.connections())
        with patch.dict(os.environ, UAIREG_SECRET_RESEARCH=self.secret):
            self.r.add("ref", "mock", secret_ref="UAIREG_SECRET_RESEARCH")
            os.environ["UAIREG_SECRET_RESEARCH"] = "changed"
            with self.assertRaisesRegex(Error, "ROTATE_REQUIRED"):
                self.r.test("ref")

    def test_T15_destinations_and_roles(self):
        with self.assertRaises(Error):
            self.r.add("x", "compatible", self.secret, options={"endpoint": "http://127.0.0.1"})
        with patch("uaireg.transport.http.client.HTTPSConnection") as https:
            with self.assertRaises(Error):
                request("GET", "https://127.0.0.1/v1", {}, None, 1)
            https.assert_not_called()
            with patch(
                "uaireg.transport.socket.getaddrinfo", return_value=[(0, 0, 0, 0, ("1.1.1.1", 443))]
            ):
                https.return_value.getresponse.return_value.status = 302
                self.assertEqual(request("GET", "https://example.com", {}, None, 1).code, 302)
                self.assertEqual(https.return_value.request.call_count, 1)
        seed(self.r)
        limited = self.reopen(
            identity=Identity(actor="app", roles={"runtime"}, apps={"portal"}, channels={"chat"})
        )
        self.assertEqual(len(limited.active("portal", "chat")), 1)
        for action in (
            limited.targets,
            limited.export,
            lambda: limited.active("portal", "system"),
            lambda: limited.rotate("research", self.secret),
        ):
            with self.assertRaisesRegex(Error, "FORBIDDEN"):
                action()
        token = "z" * 32
        api = TestClient(create_app({token: limited}))
        self.assertEqual(api.get("/v1/targets").status_code, 401)
        res = api.post(
            "/v1/connections",
            headers={"Authorization": "Bearer " + token},
            json={"api_key": self.secret, "provider": "mock", "name": "x"},
        )
        self.assertEqual(res.status_code, 403)
        self.assertNotIn(self.secret, res.text)

    def test_T17_expiry_and_disable(self):
        _, changes = seed(self.r)
        with patch("uaireg.checks.now", return_value=now() + timedelta(days=2)):
            self.assertEqual(self.r.active("portal", "chat"), [])
            self.assertEqual(self.r.targets()[0]["blocked"], "expired")
        self.r.save([changes[0] | {"enabled": False, "default": False}], 1)
        with self.assertRaisesRegex(Error, "NO_ACTIVE_MODEL"):
            self.reopen().invoke("portal", "chat", "chat", "hello")
        self.r.disable("research", True)
        self.assertFalse(self.reopen().connections())

    def test_T18_migration(self):
        seed(self.r)
        to = "sqlite" if self.engine == "file" else "file"
        other = self.root / "other"
        expected = self.r.targets()
        self.assertTrue(self.r.migrate(other, to)["verified"])
        dest = Registry(other, storage=to, master=self.master)
        self.assertEqual(dest.targets(), expected)
        dest.migrate(self.root / "back", self.engine)
        self.assertEqual(
            Registry(self.root / "back", storage=self.engine, master=self.master).targets(), expected
        )
        with patch("uaireg.storage.atomic", side_effect=OSError), self.assertRaises(OSError):
            dest.migrate(self.root / "broken", "file")
        self.assertEqual(self.r.targets(), expected)
        self.assertEqual(dest.targets(), expected)


class SQLiteCases(Cases, TestCase):
    engine = "sqlite"


class FileCases(Cases, TestCase):
    engine = "file"
