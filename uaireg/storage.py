"""Identical transaction semantics over normalized SQLite records or a locked atomic file."""

import json
import os
import sqlite3
import stat
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock
from platformdirs import user_data_path

from .types import Error, Policy, require

TABLES = (
    "connections",
    "credentials",
    "targets",
    "groups",
    "check_runs",
    "current_status",
    "activations",
    "audit_events",
    "requests",
    "usage",
    "providers",
)


def data_home():
    return Path(os.environ.get("UAIREG_HOME", user_data_path("uaireg", appauthor=False))).absolute()


def dumps(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )


def check_path(path):
    require(
        ".." not in path.parts
        and path.is_absolute()
        and not (os.path.isreserved(path) if hasattr(os.path, "isreserved") else path.is_reserved())
        if os.name == "nt"
        else ".." not in path.parts and path.is_absolute(),
        "UNSAFE_PATH",
    )
    for p in (path, *path.parents):
        # A concurrent FileLock release can remove .registry.lock at any time.
        # Use a single non-following snapshot for all link checks on each component.
        try:
            info = p.lstat()
            # A lock pending deletion on Windows can briefly report zero links.
            # Recheck the path, never accept zero or multiple links as a valid file.
            if p == path and p.suffix == ".lock":
                for _ in range(3):
                    if info.st_nlink != 0 or not stat.S_ISREG(info.st_mode):
                        break
                    time.sleep(0.002)
                    info = p.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise Error("UNSAFE_PATH")
        if p == path and stat.S_ISREG(info.st_mode):
            require(info.st_nlink == 1, "UNSAFE_PATH")


def private(path):
    path = Path(path).absolute()
    check_path(path)
    require(
        path.parent != path
        and path
        not in (
            Path.home(),
            Path.cwd(),
            Path(__file__).resolve().parent.parent,
            Path(tempfile.gettempdir()),
        ),
        "PRIVATE_PATH_REQUIRED",
    )
    project = Path(__file__).resolve().parent.parent
    # Public source checkouts do not ship local authoring instructions.
    if (project / "MARKDOWN.MD").is_file() or (
        (project / "pyproject.toml").is_file() and (project / "uaireg" / "__init__.py").is_file()
    ):
        require(project not in path.parents, "PRIVATE_PATH_REQUIRED")
    if not path.exists():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(path.is_dir(), "PRIVATE_PATH_REQUIRED")
    if os.name == "nt":
        # Do not replace ACLs of arbitrary nonempty directories (including project roots).
        allowed = {
            "profiles.json",
            "profiles.lock",
            "profiles",
            "workspaces",
            "vault",
            "master.dpapi",
            "master.lock",
            ".registry.lock",
            "registry.sqlite3",
            "settings.json",
            "registry.sqlite3-journal",
            "registry.sqlite3-wal",
            "registry.sqlite3-shm",
            "local",
        }
        for child in path.iterdir():
            require(
                child.name in allowed
                or child.name.startswith(".uaireg-")
                or (child.name.startswith(("c_", "run_")) and child.suffix == ".lock"),
                "PRIVATE_PATH_REQUIRED",
            )
            check_path(child)
        from .windows import protect_path

        protect_path(path)
    else:
        require(
            path.stat().st_uid == os.getuid() and path.stat().st_mode & 0o077 == 0,
            "PRIVATE_PATH_REQUIRED",
        )
    return path


def atomic(path, data):
    check_path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".uaireg-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        if os.name != "nt":
            handle = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(handle)
            finally:
                os.close(handle)
    finally:
        Path(tmp).unlink(missing_ok=True)


class Store:
    def __init__(self, folder, storage="sqlite", workspace="local", profile="campus", language="en"):
        require(storage in ("sqlite", "file") and language in ("en", "ar"))
        self.root = private(folder)
        self.engine = storage
        self.path = self.root / ("registry.sqlite3" if storage == "sqlite" else "settings.json")
        self.lock = self.root / ".registry.lock"
        require(
            not (self.root / ("registry.sqlite3" if storage == "file" else "settings.json")).exists(),
            "STORAGE_MISMATCH",
        )
        self.initial = dict(
            schema=1,
            workspace=workspace,
            profile=profile,
            language=language,
            owner=str(os.getuid()) if os.name != "nt" else os.environ.get("USERNAME", "local"),
            revision=0,
            sequence=0,
            policy=Policy().model_dump(mode="json"),
            registry_version=1,
        )
        for p in (self.path, self.lock):
            check_path(p)
            if p.exists():
                require(p.is_file(), "UNSAFE_PATH")
                if os.name == "nt":
                    from .windows import protect_path

                    protect_path(p)
                else:
                    require(
                        p.stat().st_uid == os.getuid() and not p.stat().st_mode & 0o077,
                        "PRIVATE_PATH_REQUIRED",
                    )
        with self.tx() as s:
            require(
                all(s["profile"][k] == self.initial[k] for k in ("workspace", "profile")),
                "PROFILE_MISMATCH",
            )

    @contextmanager
    def tx(self):
        check_path(self.lock)
        with FileLock(str(self.lock), timeout=15, mode=0o600):
            check_path(self.path)
            with self._database() if self.engine == "sqlite" else self._file() as s:
                require(s["profile"]["schema"] == 1, "SCHEMA_VERSION", 1)
                yield s

    def _empty(self):
        return {"profile": self.initial.copy(), **{t: {} for t in TABLES}}

    @contextmanager
    def _file(self):
        old = self.path.read_text("utf-8") if self.path.exists() else None
        s = json.loads(old) if old is not None else self._empty()
        yield s
        new = dumps(s)
        if new != old:
            atomic(self.path, new.encode())

    @contextmanager
    def _database(self):
        for suffix in ("-journal", "-wal", "-shm"):
            check_path(Path(str(self.path) + suffix))
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=False)
        db = sqlite3.connect(self.path, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            require(version in (0, 1), "SCHEMA_VERSION", 1)
            if not version:
                for table in ("profiles", *TABLES):
                    db.execute(
                        f"CREATE TABLE {table} (id TEXT PRIMARY KEY, body TEXT NOT NULL CHECK(json_valid(body)))"
                    )
                db.execute("CREATE UNIQUE INDEX names ON connections(json_extract(body,'$.name'))")
                db.execute(
                    "CREATE UNIQUE INDEX identities ON targets(json_extract(body,'$.connection_id'),json_extract(body,'$.model'))"
                )
                db.execute(
                    "CREATE UNIQUE INDEX defaults_idx ON activations(json_extract(body,'$.app'),json_extract(body,'$.channel'),json_extract(body,'$.operation')) WHERE json_extract(body,'$.default')=1"
                )
                db.execute("PRAGMA user_version=1")
            row = db.execute("SELECT body FROM profiles WHERE id='main'").fetchone()
            s = {"profile": json.loads(row[0]) if row else self.initial.copy()}
            old = {}
            for t in TABLES:
                old[t] = dict(db.execute(f"SELECT id,body FROM {t}"))
                s[t] = {k: json.loads(v) for k, v in old[t].items()}
            yield s
            profile = dumps(s["profile"])
            if not row or profile != row[0]:
                db.execute("INSERT OR REPLACE INTO profiles VALUES ('main',?)", (profile,))
            for t in TABLES:
                changed = {k: v for k, obj in s[t].items() if (v := dumps(obj)) != old[t].get(k)}
                if not changed and len(old[t]) == len(s[t]):
                    continue
                db.executemany(
                    f"DELETE FROM {t} WHERE id=?",
                    [(k,) for k in (old[t].keys() - s[t].keys()) | changed.keys()],
                )
                db.executemany(f"INSERT INTO {t} VALUES (?,?)", changed.items())
            db.commit()
        finally:
            db.close()

    def migrate(self, dest):
        require(dest.root.resolve() != self.root.resolve(), "NEW_DIRECTORY_REQUIRED")
        with self.tx() as source:
            require(
                not any(r["state"] in ("running", "queued") for r in source["check_runs"].values()),
                "RUN_BUSY",
            )
            with dest.tx() as target:
                require(not any(target[k] for k in TABLES), "DESTINATION_NOT_EMPTY")
                target.update(source)
            with dest.tx() as target:
                require(dumps(target) == dumps(source), "MIGRATION_MISMATCH", 1)
            return {"verified": True, "storage": dest.engine, "path": str(dest.path)}
