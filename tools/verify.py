"""Stable, CI-friendly output. The full profile uses installed SDKs and loopback HTTP."""

import io
import os
import subprocess
import sys
import unittest
import warnings
from pathlib import Path


def run(args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def main():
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
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using .*starlette.testclient.*")
        suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
        detail = io.StringIO()
        result = unittest.TextTestRunner(stream=detail, verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped:
        print(detail.getvalue(), file=sys.stderr)
        return 1
    assert result.testsRun >= (84 if full else 81)
    label = " + PHP + TypeScript + JVM + .NET + Chrome" if full else ""
    print(f"PASS: {result.testsRun} tests | SQLite + JSON | CLI + Python + REST{label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
