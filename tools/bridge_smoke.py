"""Optional, local test with openai and FastAPI installed in the test interpreter."""

import os
import secrets
import subprocess
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.test_interfaces import server
from uaireg import Registry
from uaireg.demo import seed

with TemporaryDirectory() as d:
    p = Path(d)
    r = Registry(p / "store", master=secrets.token_bytes(32))
    seed(r)
    r.register_integration(
        dict(id="portal", name="Campus", channels=["chat", "system"], groups=["auto.provider.mock"])
    )
    secret = r.issue_key("portal", "sdk")["api_key"]
    with server(r, secrets.token_hex(32), runtime_only=True) as url:
        for kit, program in [
            (
                "openai",
                """import client,openai
assert len(client.models())==2
assert client.chat('sdk')=='Mock: sdk'
assert len(client.embeddings('sdk'))==3
with client.client() as api:
 stream=api.chat.completions.create(model="default",messages=[dict(role="user",content="stream")],stream=True)
 assert "".join(c.choices[0].delta.content or "" for c in stream)=="Mock: stream"
print("OpenAI Python",openai.__version__,"list, chat, embeddings, SSE: PASS")""",
            ),
            (
                "fastapi",
                """from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from fastapi_host import router
ok=False
def allow():
 if not ok: raise HTTPException(403)
app=FastAPI()
app.include_router(router(allow))
test=TestClient(app)
assert test.get("/api/chat-models").status_code==403
ok=True
assert len(test.get("/api/chat-models").json())==1
assert test.post("/api/chat",json={"text":"host"}).json()["output"]=="Mock: host"
print("FastAPI bridge: permission, list, chat PASS")""",
            ),
        ]:
            with zipfile.ZipFile("uaireg/kits/" + kit + ".zip") as z:
                z.extractall(p)
            subprocess.run(
                [sys.executable, "-c", program],
                cwd=p / ("uaireg-" + kit),
                env=dict(
                    os.environ,
                    UAIREG_URL=url,
                    UAIREG_API_KEY=secret,
                    UAIREG_APP_ID="portal",
                    PYTHONPATH="",
                ),
                check=True,
            )
