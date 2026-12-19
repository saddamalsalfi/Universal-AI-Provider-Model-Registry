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
from uaireg.api import create_app
from uaireg.catalog import SOURCE, normalize_catalog
from uaireg.transport import Reply

from .test_acceptance import cli
from .test_interfaces import server


class CatalogTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.master = secrets.token_bytes(32)
        self.r = Registry(self.folder / "private", master=self.master)
        self.token = secrets.token_hex(32)

    def test_browse_before_account(self):
        with patch("uaireg.transport.request") as send:
            d = self.r.catalog()
            self.assertGreaterEqual(d["source_count"], 300)
            self.assertGreaterEqual(d["model_count"], 10000)
            self.assertEqual(d["model_count"], sum(p["model_count"] for p in d["providers"]))
            self.assertEqual(len(self.r.providers()), d["provider_count"] + 1)
            ids = set()
            for offset in range(0, d["model_count"], 500):
                for row in self.r.catalog_models(offset=offset, limit=500)["items"]:
                    self.assertTrue(row["display_name"])
                    ids.add((row["provider_id"], row["model"]))
            self.assertEqual(len(ids), d["model_count"])
            self.assertTrue(self.r.catalog_models("gemini", query="gemini")["total"])
            self.assertTrue(self.r.catalog_models(query="gpt-5.4")["total"])
            self.assertFalse(self.r.targets())
            self.assertFalse(self.r.connections())
            send.assert_not_called()

    def test_catalog_provenance_and_discovery(self):
        for engine in ("sqlite", "file"):
            r = Registry(self.folder / engine, storage=engine, master=self.master)
            r.add("a", "openai", "synthetic-only")
            r.add("b", "anthropic", "synthetic-only")
            first = r.catalog_models("openai", query="gpt-5.4")["items"][0]
            mid = first["model"]
            with patch("uaireg.transport.request") as send:
                with self.assertRaises(Error):
                    r.import_models("b", "openai", [mid])
                with self.assertRaises(Error):
                    r.import_models("a", "openai", [mid, "not-a-real-target"])
                self.assertFalse(r.targets())
                ids = r.import_models("a", "openai", [mid, mid])["target_ids"]
                self.assertEqual(len(ids), 1)
                self.assertFalse(r.active("portal", "chat"))
                t = r.targets()[0]
                self.assertEqual(t["source"], "catalog")
                self.assertEqual(t["use"]["status"], "not_checked")
                self.assertEqual(t["display_name"], first["display_name"])
                self.assertEqual(t["catalog"]["cost"], first["cost"])
                send.assert_not_called()
                send.return_value = Reply(200, {"data": [{"id": mid, "owned_by": "Test vendor"}]})
                self.assertEqual(r.discover("a")["target_ids"], ids)
                self.assertEqual(r.targets()[0]["source"], "discovery")
                send.return_value = Reply(200, {"id": mid})
                run = r.check(
                    mode="both", scope={"type": "model", "target_id": ids[0]}, operation="chat"
                )
                self.assertEqual(run["results"][-1]["reason"], "price_unknown")
                self.assertEqual(send.call_count, 2)
                self.assertFalse(r.active("portal", "chat"))

    def test_review_destinations(self):
        p = next(p for p in self.r.catalog()["providers"] if p["integration"] == "review")
        pid = p["provider_id"]
        with patch("uaireg.transport.request") as send:
            with self.assertRaises(Error):
                self.r.add("x", pid, "synthetic-only")
            with self.assertRaises(Error):
                self.r.approve_provider(pid, "https://example.org/mismatch")
            limited = Registry(
                self.folder / "private",
                master=self.master,
                identity=Identity(actor="reader", roles={"operator"}),
            )
            with self.assertRaises(Error):
                limited.approve_provider(pid, p["candidate"])
            with self.assertRaises(Error):
                limited.refresh_catalog()
            self.r.approve_provider(pid, p["candidate"])
            self.r.add("x", pid, "synthetic-only")
            self.assertEqual(self.r.connections()[0]["endpoint"], p["candidate"])
            send.assert_not_called()

    def test_invalid_refresh_keeps_previous(self):
        before = self.r.catalog()
        partial = {
            "openai": {"id": "openai", "name": "Changed", "models": {"m": {"id": "m", "name": "One"}}}
        }
        with patch("uaireg.transport.request", return_value=Reply(200, partial)) as send:
            with self.assertRaisesRegex(Error, "CATALOG_INCOMPLETE"):
                self.r.refresh_catalog()
            self.assertEqual(send.call_args.args[:4], ("GET", SOURCE, {}, None))
        self.assertEqual(self.r.catalog(), before)
        self.assertFalse(self.r._catalog_path().exists())
        partial["openai"]["api"] = "https://example.org/v1"
        partial["openai"]["npm"] = "@ai-sdk/openai-compatible"
        partial["openai"]["models"]["m"]["provider"] = {"headers": {"Authorization": "bad"}}
        clean = normalize_catalog(partial)
        self.assertNotIn("example.org", json.dumps(clean))
        self.assertNotIn("Authorization", json.dumps(clean))
        partial["openai"]["models"]["m"]["id"] = "m2"
        with self.assertRaises(Error):
            normalize_catalog(partial)

    def test_simulation_browses_real_entries_without_allowing_real_keys(self):
        c = TestClient(
            create_app({self.token: self.r}, simulation=True),
            headers={"Authorization": "Bearer " + self.token},
        )
        self.assertGreater(c.get("/v1/catalog").json()["provider_count"], 300)
        self.assertGreater(c.get("/v1/catalog/models?provider=openai").json()["total"], 1)
        self.assertEqual(
            c.post(
                "/v1/connections", json={"provider": "openai", "name": "x", "api_key": "blocked"}
            ).status_code,
            403,
        )
        self.assertEqual(c.post("/v1/catalog/refresh").status_code, 403)
        self.assertFalse(self.r.connections())

    def test_panel_login(self):
        password = secrets.token_urlsafe(16)
        c = TestClient(create_app({self.token: self.r}, session_password=password))
        self.assertNotIn(self.token, c.get("/bootstrap", headers={"x-uaireg-panel": "1"}).text)
        self.assertEqual(c.get("/v1/catalog").status_code, 401)
        self.assertEqual(c.post("/local/session", json={"password": "bad"}).status_code, 401)
        self.assertEqual(
            c.post("/local/session", json={"password": password}).json()["token"], self.token
        )
        for _ in range(5):
            c.post("/local/session", json={"password": "invalid"})
        self.assertEqual(c.post("/local/session", json={"password": password}).status_code, 429)

    def test_cli(self):
        with patch.dict(os.environ, UAIREG_HOME=str(self.folder / "cli")):
            rc, catalog, _ = cli("catalog", "list")
            self.assertEqual(rc, 0)
            self.assertEqual(catalog["model_count"], self.r.catalog()["model_count"])
            rc, items, _ = cli("catalog", "models", "--provider", "openai", "--limit", "3")
            self.assertEqual(rc, 0)
            self.assertEqual(len(items["items"]), 3)
            self.assertEqual(cli("connection", "list")[1], [])

    def test_browser_or_rest_roundtrip(self):
        password = secrets.token_urlsafe(18)
        with patch(
            "uaireg.transport.request", return_value=Reply(200, {"data": [{"id": "gpt-5.4"}]})
        ) as send:
            if os.getenv("UAIREG_INTEGRATION") == "1":
                with server(self.r, self.token, session_password=password) as url:
                    result = subprocess.run(
                        ["node", "tests/catalog.mjs"],
                        text=True,
                        capture_output=True,
                        timeout=75,
                        env=os.environ | {"UAIREG_TEST_URL": url, "UAIREG_TEST_PASSWORD": password},
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("Catalog: PASS", result.stdout)
            else:
                api = TestClient(
                    create_app({self.token: self.r}),
                    headers={"Authorization": "Bearer " + self.token},
                )
                c = api.post(
                    "/v1/connections",
                    json={"provider": "openai", "name": "office", "api_key": "test-only"},
                ).json()
                self.assertEqual(
                    api.post("/v1/connections/" + c["id"] + "/test").json()["status"], "provider_only"
                )
                self.assertTrue(
                    api.post("/v1/connections/" + c["id"] + "/discover").json()["complete"]
                )
            self.assertEqual(send.call_count, 2)
            self.assertTrue(all(x.args[0] == "GET" for x in send.call_args_list))
