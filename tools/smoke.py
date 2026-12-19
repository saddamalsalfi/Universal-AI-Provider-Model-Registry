"""Check built archives and the installed wheel across independent CLI processes."""

import base64
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


def gateway_smoke(env, cwd):
    """Start the installed runtime CLI against the migrated file profile, not the checkout."""
    import socket
    import time

    import httpx

    setup = """
from uaireg import Registry
import sys
r=Registry(sys.argv[1],profile='campus',storage='file')
r.register_integration(dict(id='portal',name='Test',channels=['chat'],groups=['auto.provider.mock']))
print(r.issue_key('portal','installed-wheel')['api_key'])
"""
    secret = subprocess.check_output(
        [sys.executable, "-c", setup, str(Path(cwd) / "portable")], cwd=cwd, env=env, text=True
    ).strip()
    assert secret.startswith("uai_key_")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    proc = subprocess.Popen(
        [sys.executable, "-m", "uaireg", "gateway", "--port", str(port), "--profile", "campus"],
        cwd=cwd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=5) as c:
            for _ in range(200):
                if proc.poll() is not None:
                    raise RuntimeError("Gateway exited before startup")
                try:
                    schema = c.get("/v1/openapi.json")
                    break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Gateway startup timeout")
            assert len(schema.json()["paths"]) == 7
            assert c.get("/docs").status_code == 200
            assert c.get("/v1/integrations").status_code == 404
            assert c.get("/v1/models").status_code == 401
            c.headers["Authorization"] = "Bearer " + secret
            assert len(c.get("/v1/models").json()["data"]) == 1
            reply = c.post("/v1/runtime/chat", json=dict(app="portal", channel="chat", text="wheel"))
            assert reply.json()["output"] == "Mock: wheel"
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.communicate(timeout=10)
    print("Installed runtime gateway + file profile: PASS")


def smoke():
    files = sorted(
        f
        for f in Path("dist").glob("*.*")
        if f.is_file() and (f.suffix != ".whl" or f.name.startswith("uaireg-0.4.1-"))
    )
    assert {f.suffix for f in files} == {".whl", ".tgz", ".jar", ".nupkg", ".zip"}
    for f in files:
        if f.suffix == ".tgz":
            with tarfile.open(f) as z:
                data = [z.extractfile(k).read() for k in z.getmembers() if k.isfile()]
        else:
            with zipfile.ZipFile(f) as z:
                assert not z.testzip()
                data = [z.read(k) for k in z.namelist()]
                if f.suffix == ".whl":
                    assert (
                        "uaireg/panel/main.js" in z.namelist()
                        and "uaireg/providers.json" in z.namelist()
                        and "uaireg/catalog.json.gz" in z.namelist()
                        and "uaireg/panel/catalog.js" in z.namelist()
                        and "uaireg/panel/groups.js" in z.namelist()
                        and "uaireg/panel/integrations.js" in z.namelist()
                        and "uaireg/panel/snippets.js" in z.namelist()
                        and "uaireg/swagger/swagger-ui-bundle.js" in z.namelist()
                        and "uaireg/kits/index.json" in z.namelist()
                        and sum(
                            n.startswith("uaireg/kits/") and n.endswith(".zip") for n in z.namelist()
                        )
                        == 32
                        and "uaireg/panel/groups.css" in z.namelist()
                        and "uaireg/models-dev.LICENSE.txt" in z.namelist()
                    )
                    assert any(n.endswith(".dist-info/licenses/LICENSE") for n in z.namelist())
                    assert any(
                        n.endswith(".dist-info/licenses/THIRD_PARTY_NOTICES.md") for n in z.namelist()
                    )
                    whl = str(f.resolve())
        assert all(b"fixture-canary-7533224" not in item for item in data)
        print(f.name, len(data), "entries", hashlib.sha256(f.read_bytes()).hexdigest()[:12])
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "installed"
        subprocess.run(
            ["uv", "pip", "install", "--no-deps", "--offline", "--target", str(target), whl],
            check=True,
        )
        env = os.environ.copy()
        env.update(UAIREG_HOME=str(Path(tmp) / "vault-root"), PYTHONPATH=str(target))
        if os.name == "nt":
            env.pop("UAIREG_MASTER_KEY", None)
        else:
            env["UAIREG_MASTER_KEY"] = base64.b64encode(os.urandom(32)).decode()

        def run(*args, rc=0, data=""):
            result = subprocess.run(
                [sys.executable, "-m", "uaireg", *args, "--format", "json"],
                env=env,
                cwd=tmp,
                text=True,
                input=data,
                capture_output=True,
                encoding="utf8",
            )
            assert result.returncode == rc, (result.returncode, result.stderr)
            return json.loads(result.stdout)

        source = subprocess.check_output(
            [sys.executable, "-c", "import uaireg;print(uaireg.__file__)"],
            cwd=tmp,
            env=env,
            text=True,
        )
        assert str(target) in source, source
        run("init", "--profile", "campus", "--storage", "sqlite")
        assert run("catalog", "list")["model_count"] >= 10000
        run(
            "connection",
            "add",
            "research",
            "--provider",
            "mock",
            "--key-stdin",
            data="synthetic-qa-only",
        )
        ids = run("models", "discover", "--connection", "research")["target_ids"]
        assert run("check", "both", "--all", rc=4)["summary"]["success"] == 2
        run(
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
        assert run("chat", "--app", "portal", "--confirm", data="ping")["output"] == "Mock: ping"
        if os.name == "nt":
            assert (Path(env["UAIREG_HOME"]) / "vault" / "master.dpapi").is_file()
        run("storage", "migrate", "--to", "file", "--destination", str(Path(tmp) / "portable"))
        assert run("chat", "--app", "portal", "--confirm", data="ping")["output"] == "Mock: ping"
        print("Wheel + vault + restart + migration: PASS")
        gateway_smoke(env, tmp)


if __name__ == "__main__":
    smoke()
