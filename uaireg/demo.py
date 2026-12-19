"""Offline acceptance demo; intentionally isolated from all configured profiles."""

import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import Registry
from .types import Error, require


def seed(r):
    r.add("research", "mock", secrets.token_hex(24))
    run = r.discover("research", then_check="both")["run"]
    rows = r.targets()
    changes = [
        dict(
            target_id=rows[i]["target_id"],
            operation=op,
            channel=channel,
            enabled=True,
            default=True,
            app="portal",
        )
        for i, (op, channel) in enumerate([("chat", "chat"), ("embeddings", "system")])
    ]
    r.save(changes, 0)
    return run, changes


def demo(storage="sqlite", language="en", panel=False, port=8787):
    with TemporaryDirectory() as d:
        master = secrets.token_bytes(32)

        def reopen():
            return Registry(Path(d) / "campus", storage=storage, language=language, master=master)

        r = reopen()
        run, changes = seed(r)
        r = reopen()
        chat = r.invoke("portal", "chat", "chat", "Hello")
        vector = r.invoke("portal", "system", "embeddings", "Hello")
        try:
            r.invoke("portal", "system", "chat", "Hello", chat["target_id"])
        except Error as exc:
            require(exc.code == "NO_ACTIVE_MODEL")
        else:
            raise Error("CHANNEL_ISOLATION_FAILED", 1)
        r.rotate("research", secrets.token_hex(24))
        r = reopen()
        require(not r.active("portal", "chat"))
        r.check(mode="both", scope={"type": "all"})
        require(not r.active("portal", "chat"))
        r.save(changes, r.activations()["revision"])
        if panel:
            from .api import serve

            serve(r, port, simulation=True)
        return {
            "profile": "campus",
            "storage": storage,
            "simulation": True,
            "run_id": run["id"],
            "summary": run["summary"],
            "chat": chat,
            "embeddings": vector,
            "wrong_channel": "NO_ACTIVE_MODEL",
            "rotation": "rechecked_and_reapproved",
            "targets": r.targets(),
        }
