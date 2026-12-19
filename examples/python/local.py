"""Persist only for the lifetime of this offline example."""

import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from uaireg import Registry

with TemporaryDirectory() as root:
    r = Registry(Path(root) / "campus", master=secrets.token_bytes(32))
    r.add("research", "mock", secrets.token_hex(20))
    batch = r.discover("research", then_check="both")
    tid = batch["target_ids"][0]
    r.save(
        [
            dict(
                target_id=tid,
                channel="chat",
                app="portal",
                operation="chat",
                enabled=True,
                default=True,
            )
        ],
        revision=0,
    )
    print(r.invoke("portal", "chat", "chat", "Hello")["output"])
