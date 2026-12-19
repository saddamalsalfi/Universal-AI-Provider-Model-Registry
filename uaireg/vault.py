"""Authenticated, context-bound credentials. Never write a cleartext fallback."""

import base64
import hashlib
import hmac
import os
import re
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from filelock import FileLock

from .storage import atomic, check_path, data_home, private
from .types import Error, require, utc


def system_key():
    try:
        if value := os.environ.get("UAIREG_MASTER_KEY"):
            return base64.b64decode(value, validate=True)
        if os.name == "nt":
            from .windows import dpapi

            path = private(data_home() / "vault") / "master.dpapi"
            check_path(path)
            check_path(path.with_suffix(".lock"))
            with FileLock(str(path.with_suffix(".lock"))):
                if not path.exists():
                    atomic(path, dpapi(secrets.token_bytes(32)))
                return dpapi(path.read_bytes(), True)
        import keyring

        require(
            type(keyring.get_keyring()).__module__.startswith(
                ("keyring.backends.SecretService", "keyring.backends.macOS")
            ),
            "PROTECTION_UNAVAILABLE",
            1,
        )
        with FileLock(str(private(data_home() / "vault") / "master.lock")):
            value = keyring.get_password("uaireg", "master")
            if not value:
                value = base64.b64encode(secrets.token_bytes(32)).decode()
                keyring.set_password("uaireg", "master", value)
            return base64.b64decode(value, validate=True)
    except Exception:
        raise Error("PROTECTION_UNAVAILABLE", 1) from None


class Vault:
    def __init__(self, workspace, profile, master):
        self.namespace = f"{workspace}/{profile}"
        self.master = master

    def key(self):
        if self.master is None:
            self.master = system_key()
        require(
            isinstance(self.master, bytes) and len(self.master) == 32, "PROTECTION_UNAVAILABLE", 1
        )
        return self.master

    def context(self, c):
        return f"{self.namespace}/{c['id']}/{c['provider']}/{c['endpoint']}/{c['version']}/{c['config']}".encode()

    def resolve(self, ref):
        require(
            isinstance(ref, str) and re.fullmatch("UAIREG_SECRET_[A-Z0-9_]{1,100}", ref),
            "INVALID_REFERENCE",
        )
        return os.environ.get(ref, "")

    def seal(self, c, secret, ref=None):
        require(not (secret and ref))
        if ref:
            secret = self.resolve(ref)
        require(
            isinstance(secret, str)
            and 0 < len(secret) <= 4096
            and secret.isascii()
            and secret.isprintable()
            and not secret.isspace(),
            "KEY_REQUIRED",
            3,
        )
        key = self.key()
        nonce = secrets.token_bytes(12)
        data = secret.encode()
        if ref:
            data = hmac.digest(key, self.context(c) + data, "sha256")
        sealed = AESGCM(key).encrypt(nonce, data, self.context(c))
        return dict(
            key_id=hashlib.sha256(key).hexdigest()[:16],
            key_version=1,
            version=c["version"],
            created=utc(),
            ref=ref,
            nonce=nonce.hex(),
            ciphertext=sealed.hex(),
        )

    def read(self, s, c):
        if not c["has_key"]:
            return None
        try:
            record = s["credentials"][c["id"]]
            key = self.key()
            value = AESGCM(key).decrypt(
                bytes.fromhex(record["nonce"]), bytes.fromhex(record["ciphertext"]), self.context(c)
            )
            if record["ref"]:
                secret = self.resolve(record["ref"])
                require(
                    secret
                    and hmac.compare_digest(
                        value, hmac.digest(key, self.context(c) + secret.encode(), "sha256")
                    ),
                    "ROTATE_REQUIRED",
                    3,
                )
                return secret
            return value.decode()
        except Error:
            raise
        except Exception:
            raise Error("PROTECTION_UNAVAILABLE", 1) from None
