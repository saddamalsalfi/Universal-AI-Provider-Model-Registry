"""Portable snapshot. Credentials, external references and effective approvals are omitted."""

import json
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .storage import TABLES, check_path, dumps
from .types import Error, require

MAGIC = b"UAIREG/1\n"


class Snapshots:
    def backup(self, path):
        self._allow()
        path = Path(path).absolute()
        check_path(path)
        with self.store.tx() as s:
            portable = json.loads(dumps(s))
            for k in ("credentials", "activations", "current_status", "requests", "usage"):
                portable[k] = {}
            for app in portable["profile"].get("integrations", {}).values():
                app.update(keys={}, enabled=False)
            for c in portable["connections"].values():
                c["has_key"] = False
                if c["state"] != "deleted":
                    c["state"] = "disabled"
                c["version"] += 1
            for run in portable["check_runs"].values():
                if run["state"] != "completed":
                    run["state"] = "cancelled"
                    run["inflight"] = None
            portable["profile"]["revision"] += 1
            nonce = os.urandom(12)
            cipher = AESGCM(self._vault.key()).encrypt(nonce, dumps(portable).encode(), MAGIC)
            fd = os.open(
                path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600
            )
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(MAGIC + nonce + cipher)
                    stream.flush()
                    os.fsync(stream.fileno())
            except OSError:
                path.unlink(missing_ok=True)
                raise
            self._audit(s, "snapshot.export", self.profile)
        return {"encrypted": True, "credentials_included": False}

    def restore(self, path):
        self._allow()
        path = Path(path).absolute()
        check_path(path)
        require(path.is_file() and path.stat().st_size <= 256 * 1024 * 1024, "INVALID_BACKUP")
        data = path.read_bytes()
        require(data.startswith(MAGIC), "INVALID_BACKUP")
        data = data[len(MAGIC) :]
        try:
            portable = json.loads(AESGCM(self._vault.key()).decrypt(data[:12], data[12:], MAGIC))
            profile = portable["profile"]
            require(
                profile["workspace"] == self.workspace
                and profile["profile"] == self.profile
                and profile["schema"] == 1,
                "PROFILE_MISMATCH",
            )
            require(
                not portable["credentials"]
                and not portable["activations"]
                and all(
                    not a["keys"] and not a["enabled"]
                    for a in profile.get("integrations", {}).values()
                )
                and all(c["state"] != "active" for c in portable["connections"].values()),
                "INVALID_BACKUP",
            )
        except Exception:
            raise Error("INVALID_BACKUP", 1) from None
        with self.store.tx() as s:
            require(not any(s[k] for k in TABLES), "DESTINATION_NOT_EMPTY")
            profile["owner"] = s["profile"]["owner"]
            s.update(portable)
            self._audit(s, "snapshot.restore", self.profile, "rotate_required")
        return {"restored": True, "connections_disabled": True, "credentials_restored": False}
