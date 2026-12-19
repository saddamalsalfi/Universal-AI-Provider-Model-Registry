"""T16: drive CLI, reopen the persisted store, then inspect one shared loopback server."""

import asyncio
import json
import os
import secrets
import socket
import subprocess
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path

import uvicorn

from uaireg.api import create_app
from uaireg.sdk import AsyncClient, Client

from .test_acceptance import Cases, cli


@contextmanager
def server(r, token, **options):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        app = create_app({token: r}, **options)
        srv = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error", ws="none"))
        thread = threading.Thread(target=srv.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(300):
                if srv.started:
                    break
                time.sleep(0.02)
            if not srv.started:
                raise RuntimeError("START_TIMEOUT")
            yield "http://127.0.0.1:" + str(sock.getsockname()[1])
        finally:
            srv.should_exit = True
            thread.join(10)


class T16:
    setUp = Cases.setUp
    reopen = Cases.reopen

    def test_T16_cli_sdk_rest_panel(self):
        cmd = cli

        def ok(*args, **kwargs):
            rc, data, err = cmd(*args, **kwargs)
            self.assertEqual(rc, 0, err)
            return data

        ok(
            "init",
            "--profile",
            "campus",
            "--storage",
            self.engine,
            "--path",
            str(self.root / "profile"),
        )
        ok("connection", "add", "research", "--provider", "mock", "--key-stdin", secret=self.secret)
        ids = ok("models", "discover", "--connection", "research")["target_ids"]
        self.assertEqual(len(ids), 4)
        self.assertEqual(cmd("check", "both", "--all")[0], 4)
        for tid, channel, op in [(ids[0], "chat", "chat"), (ids[1], "system", "embeddings")]:
            ok(
                "models",
                "enable",
                "--model",
                tid,
                "--app",
                "portal",
                "--channel",
                channel,
                "--operation",
                op,
                "--default",
            )
        self.assertEqual(
            ok("chat", "--confirm", "--app", "portal", secret="ping")["output"], "Mock: ping"
        )
        token = secrets.token_hex(32)
        with server(self.reopen(), token) as url:
            client = Client(url, token)
            self.assertEqual(client.models("portal", "chat")[0]["target_id"], ids[0])
            self.assertEqual(
                asyncio.run(AsyncClient(url, token).models("portal", "system"))[0]["target_id"],
                ids[1],
            )
            rows = client.request("GET", "targets")["items"]
            self.assertEqual(
                [r["use"]["status"] for r in rows], ["usable", "usable", "denied", "quota_exhausted"]
            )
            if os.getenv("UAIREG_NATIVE") == "1":
                env = os.environ | {"UAIREG_URL": url, "UAIREG_TOKEN": token}
                for command in [
                    [
                        "java",
                        "-cp",
                        os.pathsep.join(["dist/uaireg-0.1.0.jar", "dist/jvm"]),
                        "Example",
                    ],
                    ["dotnet", "examples/dotnet/bin/Release/net10.0/Example.dll"],
                ]:
                    result = subprocess.run(
                        command, env=env, capture_output=True, text=True, timeout=35
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout)[0]["target_id"], ids[0])
            if os.getenv("UAIREG_INTEGRATION") == "1":
                self.r.group("sample", selected=ids[:2])
                env = os.environ | {
                    "UAIREG_TEST_URL": url,
                    "UAIREG_TEST_TOKEN": token,
                    "UAIREG_TEST_TARGET": ids[0],
                }
                for prog, path in [
                    ("php", "tests/client.php"),
                    ("node", "tests/client.mjs"),
                    ("node", "tests/panel.mjs"),
                ]:
                    sub = subprocess.run(
                        [prog, str(Path(path))], env=env, capture_output=True, text=True, timeout=150
                    )
                    self.assertEqual(sub.returncode, 0, sub.stderr)
                    self.assertIn("PASS", sub.stdout)
            ok("connection", "rotate", "research", "--key-stdin", secret="fresh-key")
            self.assertEqual(client.models("portal", "chat"), [])
            self.assertEqual(cmd("check", "both", "--all")[0], 4)
            self.assertFalse(client.models("portal", "chat"))
            ok(
                "models",
                "enable",
                "--model",
                ids[0],
                "--app",
                "portal",
                "--channel",
                "chat",
                "--operation",
                "chat",
                "--default",
            )
            self.assertTrue(client.models("portal", "chat"))
            ok(
                "models",
                "disable",
                "--model",
                ids[0],
                "--app",
                "portal",
                "--channel",
                "chat",
                "--operation",
                "chat",
            )
            self.assertFalse(client.models("portal", "chat"))


class FileInterfaces(T16, unittest.TestCase):
    engine = "file"


class SqlInterfaces(T16, unittest.TestCase):
    engine = "sqlite"
