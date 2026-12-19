"""Application keys and downloadable artifacts, using the offline mock only."""

import hashlib
import io
import json
import os
import secrets
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient

from uaireg import Registry
from uaireg.api import create_app
from uaireg.demo import seed
from uaireg.types import Error

from .test_interfaces import server


def auth(secret):
    return {"Authorization": "Bearer " + secret}


class Integrations(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.master = secrets.token_bytes(32)
        self.r = Registry(self.root / "store", master=self.master)
        _, self.changes = seed(self.r)
        self.owner = secrets.token_hex(32)
        self.spec = dict(
            id="portal", name="Portal", channels=["chat", "system"], groups=["auto.provider.mock"]
        )
        self.api = TestClient(create_app({self.owner: self.r}), headers=auth(self.owner))
        self.path = "/v1/integrations"

    def register(self, **opts):
        result = self.api.post(self.path, json=self.spec | opts)
        self.assertEqual(result.status_code, 201, result.text)
        data = self.api.post(self.path + "/portal/keys", json={"label": "test"}).json()
        self.secret = data["api_key"]
        self.kid = data["key"]["id"]
        self.h = auth(self.secret)
        self.app = self.r.application_client(self.secret)
        return self.app

    def test_key_lifecycle(self):
        app = self.register()
        public = self.api.get(self.path).text
        self.assertNotIn("digest", public)
        self.assertNotIn(
            self.secret, public + json.dumps(self.r.export()) + json.dumps(self.r.audit())
        )
        with self.r.store.tx() as s:
            self.assertNotIn(self.secret, str(s))
        self.assertEqual(
            self.api.post(self.path, json=self.spec).json()["error"]["code"], "DUPLICATE_INTEGRATION"
        )
        self.assertEqual(
            self.api.patch(self.path + "/portal", json={"enabled": False}).status_code, 200
        )
        self.assertRaises(Error, app.active, "portal", "chat")
        self.r.integration_state("portal", True)
        self.assertEqual(len(app.active("portal", "chat")), 1)
        issued = self.r.issue_key("portal", "replacement", replace=self.kid)
        self.assertRaises(Error, app.active, "portal", "chat")
        self.assertEqual(self.api.get("/v1/models", headers=self.h).status_code, 401)
        self.assertEqual(self.api.get("/v1/models", headers=auth(issued["api_key"])).status_code, 200)
        self.assertEqual(
            self.api.delete(self.path + "/portal/keys/" + issued["key"]["id"]).status_code, 200
        )
        self.assertRaises(Error, self.r.application_client, issued["api_key"])

    def test_isolation_and_revocable_grants(self):
        app = self.register()
        self.assertEqual(len(self.r.integrations()[0]["effective"]), 2)
        for route in [
            "integrations",
            "integration-policy",
            "connections",
            "kits",
            "kits/python",
            "audit",
            "activations",
        ]:
            self.assertEqual(self.api.get("/v1/" + route, headers=self.h).status_code, 403, route)
        other = self.spec | {"id": "second"}
        self.r.register_integration(other)
        second = self.r.application_client(self.r.issue_key("second", "another")["api_key"])
        self.assertEqual(second.active("second", "chat"), [])
        self.assertRaises(Error, second.active, "portal", "chat")
        self.assertRaises(Error, app.invoke, "second", "chat", "chat", "no")
        self.r.register_integration(
            self.spec | dict(groups=[], channels=["chat"], targets=[self.changes[1]["target_id"]]),
            edit=True,
        )
        self.assertEqual(app.active("portal", "chat"), [])
        self.assertRaises(Error, app.active, "portal", "system")
        self.assertRaises(
            Error, app.invoke, "portal", "chat", "chat", "no", self.changes[0]["target_id"]
        )
        self.assertEqual(self.r.integrations()[0]["stats"]["total"]["requests"], 0)

    def test_day_and_price(self):
        app = self.register(daily_usd="0.02")
        self.r.policy(runtime_budget_usd="1")
        with patch("uaireg.runtime.cost", return_value=Decimal("0.02")):
            app.invoke("portal", "chat", "chat", "hello")
            response = self.api.post(
                "/v1/runtime/chat",
                headers=self.h,
                json={"app": "portal", "channel": "chat", "text": "hi"},
            )
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.json()["error"]["code"], "APP_DAILY_LIMIT")
        stats = self.r.integrations()[0]["stats"]
        self.assertEqual(stats["total"]["succeeded"], 1)
        self.assertEqual(stats["today"]["usd"], "0.02")
        self.assertEqual(len(stats["by_target"]), 1)

    def test_shared_quota(self):
        self.register(rpm=1)
        second = self.r.application_client(self.r.issue_key("portal", "another")["api_key"])
        with patch("uaireg.runtime.utc", return_value="2026-12-19T01:10:22+00:00"):
            self.app.invoke("portal", "chat", "chat", "hi")
            with self.assertRaises(Error) as err:
                second.invoke("portal", "chat", "chat", "two")
            self.assertEqual(err.exception.code, "APP_RATE_LIMIT")
        self.r.register_integration(self.spec | {"daily_requests": 1}, edit=True)
        with patch("uaireg.runtime.utc", return_value="2026-12-19T01:11:22+00:00"):
            with self.assertRaises(Error) as err:
                second.invoke("portal", "chat", "chat", "three")
            self.assertEqual(err.exception.code, "APP_DAILY_LIMIT")

    def test_runtime_only(self):
        self.register()
        client = TestClient(create_app({self.owner: self.r}, runtime_only=True))
        self.assertEqual(client.get("/v1/models").status_code, 401)
        self.assertEqual(client.get("/v1/models", headers=auth(self.owner)).status_code, 401)
        self.assertEqual(len(client.get("/v1/openapi.json").json()["paths"]), 7)
        for route in ["/", "/bootstrap", "/v1/connections", self.path, "/v1/kits"]:
            self.assertEqual(client.get(route, headers=self.h).status_code, 404)
        models = client.get("/v1/models", headers=self.h).json()["data"]
        self.assertEqual(len(models), 2)
        self.assertEqual(
            client.get("/v1/models/" + models[0]["id"], headers=self.h).json(), models[0]
        )
        path = "/v1/chat/completions"
        body = dict(model="default", messages=[{"role": "user", "content": "hello"}])
        self.assertEqual(
            client.post(path, json=body, headers=self.h).json()["choices"][0]["message"]["content"],
            "Mock: hello",
        )
        stream = client.post(path, json=body | {"stream": True}, headers=self.h)
        self.assertIn("chat.completion.chunk", stream.text)
        self.assertTrue(stream.text.endswith("data: [DONE]\n\n"))
        self.assertEqual(
            client.post(path, json=body | {"tools": []}, headers=self.h).status_code, 422
        )
        for enc in ["float", "base64"]:
            data = client.post(
                "/v1/embeddings",
                headers=self.h,
                json={"input": ["Hi"], "model": "default", "encoding_format": enc},
            ).json()
            self.assertIsInstance(data["data"][0]["embedding"], str if enc == "base64" else list)
        self.assertEqual(self.r.integrations()[0]["stats"]["total"]["requests"], 4)

    def test_group_membership_and_portable_backup(self):
        self.r.group("faculty", selected=[self.changes[0]["target_id"]])
        app = self.register(groups=["faculty"])
        self.assertEqual(len(app.active("portal", "chat")), 1)
        self.r.group("faculty", selected=[self.changes[1]["target_id"]], edit=True)
        self.assertEqual(app.active("portal", "chat"), [])
        self.assertEqual(len(app.active("portal", "system")), 1)
        self.assertRaises(Error, self.r.group, "faculty", delete=True)
        self.r.backup(self.root / "portable")
        other = Registry(self.root / "other", master=self.master)
        other.restore(self.root / "portable")
        view = other.integrations()[0]
        self.assertFalse(view["enabled"])
        self.assertEqual(view["keys"], [])
        self.assertRaises(Error, other.application_client, self.secret)

    def test_reopen_expiry_and_pricing(self):
        self.register()
        reopened = Registry(self.root / "store", master=self.master)
        app = reopened.application_client(self.secret)
        self.assertEqual(len(app.active("portal", "chat")), 1)
        from datetime import timedelta

        from uaireg.types import now

        with patch("uaireg.integrations.now", return_value=now() + timedelta(days=91)):
            self.assertRaises(Error, app.active, "portal", "chat")
            self.assertFalse(self.r.integrations()[0]["keys"][0]["active"])
        self.r.add("private", "gemini", secrets.token_hex(20))
        price = dict(
            connection="private",
            operation="chat",
            estimate_usd="0",
            runtime_budget_usd="0.2",
            max_tokens=120,
        )
        path = "/v1/integration-policy"
        self.assertEqual(self.api.put(path, json=price).json()["error"]["code"], "INVALID_ESTIMATE")
        price["estimate_usd"] = "0.02"
        self.assertEqual(self.api.put(path, json=price).status_code, 200)
        self.assertEqual(reopened.policy()["prices"]["private"]["chat"], "0.02")

    def test_packages(self):
        kits = self.api.get("/v1/kits").json()
        self.assertEqual(len({k["id"] for k in kits}), 32)
        for k in kits:
            data = self.api.get("/v1/kits/" + k["id"]).content
            self.assertEqual(len(data), k["size"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), k["sha256"])
            with ZipFile(io.BytesIO(data)) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("uaireg-" + k["id"] + "/README.md", z.namelist())
                self.assertEqual(
                    z.read("uaireg-" + k["id"] + "/LICENSE"), Path("LICENSE").read_bytes()
                )
                for name in z.namelist():
                    self.assertNotIn("..", Path(name).parts)
                    self.assertNotIn(self.owner.encode(), z.read(name))
                    if k["level"] == "host" and not name.endswith(".md"):
                        self.assertNotIn(b"UAIREG_API_KEY", z.read(name))
                if k["id"] == "rest":
                    schema = json.loads(z.read("uaireg-rest/runtime.openapi.json"))
                    self.assertEqual(
                        schema, create_app({self.owner: self.r}, runtime_only=True).openapi()
                    )

    if os.getenv("UAIREG_INTEGRATION") == "1":

        def test_browser(self):
            with server(self.r, self.owner) as url:
                subprocess.run(
                    ["node", "tests/integrations.mjs"],
                    check=True,
                    timeout=80,
                    env=dict(os.environ, UAIREG_TEST_TOKEN=self.owner, UAIREG_TEST_URL=url),
                )

        def test_download_clients(self):
            self.register()
            commands = {
                "python": [
                    sys.executable,
                    "-c",
                    "from uaireg_client import Client; c=Client();assert c.models();print(c.chat('zip'))",
                ],
                "php": [
                    "php",
                    "-r",
                    r"require 'Service.php'; $c=new UAIREG\Service(); if(!$c->models())exit(1);echo $c->chat('zip');",
                ],
                "node": [
                    "node",
                    "--input-type=module",
                    "-e",
                    "import {service} from './service.mjs';const c=service(); if(!(await c.models()).length)throw Error(); console.log((await c.chat('zip')).output)",
                ],
                "powershell": [
                    "powershell" if os.name == "nt" else "pwsh",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "$ErrorActionPreference='Stop'; Import-Module ./UAIREG.psm1; if(!(Get-UairegModels)){exit 1};(Invoke-UairegChat -Text zip).output",
                ],
            }
            with server(self.r, self.owner, runtime_only=True) as url:
                for ident, cmd in commands.items():
                    with self.subTest(kit=ident):
                        data = self.api.get("/v1/kits/" + ident).content
                        with ZipFile(io.BytesIO(data)) as z:
                            z.extractall(self.root)
                        result = subprocess.run(
                            cmd,
                            env=dict(
                                os.environ,
                                UAIREG_API_KEY=self.secret,
                                UAIREG_APP_ID="portal",
                                UAIREG_URL=url,
                            ),
                            cwd=self.root / ("uaireg-" + ident),
                            text=True,
                            capture_output=True,
                            timeout=30,
                        )
                        self.assertEqual(
                            result.returncode,
                            0,
                            result.stderr.replace(self.secret, "[redacted]")[:300],
                        )
                        self.assertEqual(result.stdout.strip(), "Mock: zip")
