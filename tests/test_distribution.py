"""Release metadata and checkout safety must work without local development files."""

import json
import os
import re
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from uaireg import Error, __version__
from uaireg.demo import demo
from uaireg.storage import private


class DistributionTests(unittest.TestCase):
    def test_checkout_protection_without_authoring_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "pyproject.toml").touch()
            package = root / "uaireg"
            package.mkdir()
            (package / "__init__.py").touch()
            with patch("uaireg.storage.__file__", str(package / "storage.py")):
                with self.assertRaisesRegex(Error, "PRIVATE_PATH_REQUIRED"):
                    private(root / "user-data")
            self.assertFalse((root / "user-data").exists())

    def test_quick_start_uses_a_private_temporary_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "real"
            root.mkdir()
            alias = root
            if os.name != "nt":
                alias = Path(tmp) / "alias"
                alias.symlink_to(root, target_is_directory=True)
            with patch.object(tempfile, "tempdir", str(alias)):
                result = demo()
            self.assertTrue(result["simulation"])
            self.assertEqual(result["chat"]["output"], "Mock: Hello")
            self.assertEqual(list(root.iterdir()), [])

    def test_public_readme_and_metadata(self):
        project = tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"]
        readme = Path("README.md").read_text("utf-8")
        self.assertEqual(project["version"], __version__)
        self.assertEqual(project["license"], "MIT")
        self.assertIn(project["authors"][0]["name"], Path("LICENSE").read_text("utf-8"))
        self.assertIn(project["urls"]["Repository"], readme)
        self.assertIn("version-" + __version__, readme)
        self.assertIn('version: "' + __version__ + '"', Path("CITATION.cff").read_text("utf-8"))
        for path in ("package.json", "sdk/typescript/package.json", "sdk/php/composer.json"):
            self.assertEqual(json.loads(Path(path).read_text("utf-8"))["license"], project["license"])
        links = re.findall(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"', readme)
        for markdown, html in links:
            link = (markdown or html).split("#", 1)[0]
            if link and "://" not in link:
                self.assertTrue(Path(link).exists(), link)
