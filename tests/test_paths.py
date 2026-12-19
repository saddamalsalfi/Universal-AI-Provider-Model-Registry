"""Filesystem checks must tolerate a disappearing lock without following links."""

import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from uaireg import Error
from uaireg.storage import check_path


class PathChecks(unittest.TestCase):
    def test_released_lock_and_hardlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp).resolve() / ".registry.lock"
            lock.touch()
            original = Path.lstat
            reads = []

            def release(path):
                info = original(path)
                if path == lock:
                    reads.append(path)
                    lock.unlink()
                return info

            with patch.object(Path, "lstat", release):
                check_path(lock)
            self.assertEqual(reads, [lock])
            check_path(lock)
            lock.touch()
            link_pending = SimpleNamespace(st_mode=stat.S_IFREG, st_nlink=0)
            snapshots = [link_pending]

            def pending(path):
                return snapshots.pop() if path == lock and snapshots else original(path)

            with patch.object(Path, "lstat", pending):
                check_path(lock)
                self.assertFalse(snapshots)
            with patch.object(Path, "lstat", return_value=link_pending):
                with self.assertRaisesRegex(Error, "UNSAFE_PATH"):
                    check_path(lock)
            lock.with_name("alias").hardlink_to(lock)
            with self.assertRaisesRegex(Error, "UNSAFE_PATH"):
                check_path(lock)
