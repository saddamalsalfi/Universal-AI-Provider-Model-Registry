"""Stable, CI-friendly output. The full profile uses installed SDKs and loopback HTTP."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
from contextlib import contextmanager
from pathlib import Path


def run(args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


@contextmanager
def fixture_owner():
    """Create CI test files as the runner user, not the Administrators group."""
    if os.name != "nt" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        yield
        return

    import ctypes as ct
    from ctypes import wintypes as wt

    adv = ct.WinDLL("advapi32", use_last_error=True)
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    token = wt.HANDLE()
    query, adjust_default = 0x0008, 0x0080
    token_user, token_owner = 1, 4

    def check(result):
        if not result:
            raise ct.WinError(ct.get_last_error())

    def info(kind):
        size = wt.DWORD()
        adv.GetTokenInformation(token, kind, None, 0, ct.byref(size))
        buf = ct.create_string_buffer(size.value)
        check(adv.GetTokenInformation(token, kind, buf, size, ct.byref(size)))
        return buf

    def set_owner(buf):
        # Both TOKEN_USER and TOKEN_OWNER start with a SID pointer.
        owner = ct.c_void_p.from_buffer(buf)
        check(adv.SetTokenInformation(token, token_owner, ct.byref(owner), ct.sizeof(owner)))

    # Only affect the default owner of new objects in this test process.
    # Leave the registry's owner checks, existing files and privileges intact.
    check(adv.OpenProcessToken(wt.HANDLE(-1), query | adjust_default, ct.byref(token)))
    try:
        original = info(token_owner)
        set_owner(info(token_user))
        try:
            yield
        finally:
            set_owner(original)
    finally:
        kernel.CloseHandle(token)


def main():
    # macOS may expose its temporary root via the /var symlink.
    tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve(strict=True))
    full = "--full" in sys.argv
    if full:
        os.environ.update(
            UAIREG_INTEGRATION="1",
            UAIREG_MATRIX="1",
            UAIREG_NATIVE="1",
            DOTNET_CLI_TELEMETRY_OPTOUT="1",
            PYTHON=sys.executable,
        )
        run(["node", "node_modules/typescript/bin/tsc", "-p", "sdk/typescript"])
        Path("dist/jvm").mkdir(exist_ok=True, parents=True)
        run(
            [
                "javac",
                "--release",
                "17",
                "-d",
                "dist/jvm",
                *map(str, Path("sdk/jvm/src/io/uaireg").glob("*.java")),
            ]
        )
        run(["jar", "--create", "--file", "dist/uaireg-0.1.0.jar", "-C", "dist/jvm", "io"])
        run(
            [
                "javac",
                "--release",
                "17",
                "-cp",
                "dist/uaireg-0.1.0.jar",
                "-d",
                "dist/jvm",
                "examples/java/Example.java",
            ]
        )
        run(["dotnet", "build", "examples/dotnet", "-c", "Release", "--nologo"])
        run(["dotnet", "pack", "sdk/dotnet", "-c", "Release", "--no-build", "--nologo", "-o", "dist"])
    with fixture_owner(), warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using .*starlette.testclient.*")
        suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
        detail = io.StringIO()
        result = unittest.TextTestRunner(stream=detail, verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped:
        print(detail.getvalue(), file=sys.stderr)
        return 1
    assert result.testsRun >= (85 if full else 82)
    label = " + PHP + TypeScript + JVM + .NET + Chrome" if full else ""
    print(f"PASS: {result.testsRun} tests | SQLite + JSON | CLI + Python + REST{label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
