"""Small local release gate for well-known token formats, private keys and canaries."""

import re
from pathlib import Path
from zipfile import ZipFile

PATTERNS = [
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    rb"\bsk-(?:proj-|ant-)?[a-zA-Z0-9_-]{24,}",
    rb"\bAIza[a-zA-Z0-9_-]{35}",
    rb"\bAKIA[A-Z0-9]{16}",
    rb"\buai_key_[a-z0-9]{12,}\.[A-Za-z0-9_-]{40,}",
    rb"\bgh[pousr]_[A-Za-z0-9]{30,}",
]


def scan():
    findings = []
    for path in Path(".").rglob("*"):
        if any(
            part
            in {
                ".venv",
                "node_modules",
                ".git",
                ".ruff_cache",
                "obj",
                "bin",
                "__pycache__",
                "release",
            }
            for part in path.parts
        ):
            continue
        if not path.is_file() or path.is_symlink():
            continue
        if path.name in (".env", "settings.json", "registry.sqlite3") or path.suffix in (
            ".key",
            ".dpapi",
        ):
            findings.append(str(path))
        if path.suffix in {".zip", ".whl", ".jar", ".nupkg"}:
            with ZipFile(path) as z:
                files = [(str(path) + ":" + item, z.read(item)) for item in z.namelist()]
        else:
            files = [(str(path), path.read_bytes())]
        for name, data in files:
            if any(re.search(pattern, data) for pattern in PATTERNS):
                findings.append(name)
    return findings


if __name__ == "__main__":
    found = scan()
    if found:
        raise SystemExit("REVIEW: " + ", ".join(found))
    print("PASS: no matching secret patterns")
