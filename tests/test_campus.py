"""Public acceptance path; no test reaches a live provider."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from uaireg import Error, Registry


class Campus(unittest.TestCase):
    def test_campus(self):
        for engine in ("sqlite", "file"):
            with self.subTest(engine=engine), TemporaryDirectory() as d:

                def open_again(engine=engine):
                    return Registry(Path(d) / "campus", storage=engine, master=b"x" * 32)

                r = open_again()
                r.add("research", "mock", "synthetic-only-A")
                ids = r.discover("research")["target_ids"]
                self.assertEqual(len(ids), 4)
                self.assertFalse(any(t["activations"] for t in r.targets()))
                run = r.check(mode="both", scope={"type": "all"})
                self.assertEqual(
                    [x["status"] for x in run["results"] if x["stage"] == "use"],
                    ["usable", "usable", "denied", "quota_exhausted"],
                )
                changes = [
                    dict(
                        target_id=ids[i],
                        app="portal",
                        operation=op,
                        channel=ch,
                        enabled=True,
                        default=True,
                    )
                    for i, (op, ch) in enumerate([("chat", "chat"), ("embeddings", "system")])
                ]
                r.save(changes, r.activations()["revision"])
                r = open_again()
                self.assertEqual(len(r.runs()), 1)
                self.assertEqual(r.invoke("portal", "chat", "chat", "Ping")["target_id"], ids[0])
                self.assertTrue(r.invoke("portal", "system", "embeddings", "Ping")["output"])
                with self.assertRaises(Error):
                    r.invoke("portal", "system", "chat", "Ping", ids[0])
                r.rotate("research", "synthetic-only-B")
                r = open_again()
                self.assertEqual(r.active("portal", "chat"), [])
                self.assertEqual(r.run(run["id"])["results"], run["results"])
                self.assertEqual(r.targets()[0]["connect"]["status"], "not_checked")
                r.check(mode="both", scope={"type": "all"})
                self.assertEqual(r.active("portal", "chat"), [])
                r.save(changes, r.activations()["revision"])
                self.assertEqual(len(r.active("portal", "chat")), 1)
