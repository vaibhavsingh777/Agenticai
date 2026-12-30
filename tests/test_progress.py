import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from service import library, progress


class ProgressTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = patch.object(library, "ROOT", Path(temp.name))
        root.start()
        self.addCleanup(root.stop)
        self.graph = dict(items={"A": {}, "B": {}}, edges=[dict(source="A", target="B")])

    def log(self, session, ok, now=100):
        progress.log("course", session, [SimpleNamespace(id="q", options=4)],
                     [dict(label="A", correct=ok)], now)

    def report(self, at=100):
        return progress.dashboard("course", self.graph, at)

    def test_bkt(self):
        self.assertAlmostEqual(progress.update(.25, True, 4), .6)
        self.assertLess(progress.update(.25, False, 4), .25)
        self.assertLess(progress.update(.25, True, 2), .6)

    def test_review_priority_and_isolation(self):
        self.log("a", False)
        self.assertEqual(self.report(699)["due"], 0)
        self.assertEqual(self.report(700)["recommendation"], "A")
        self.assertEqual(self.report(700)["due"], 1)
        self.assertEqual(progress.dashboard("other", self.graph)["attempts"], 0)

    def test_retry(self):
        self.log("a", True)
        self.log("a", True)
        with self.assertRaises(ValueError):
            self.log("a", False)
        self.assertEqual(self.report()["attempts"], 1)

    def test_spacing(self):
        self.log("a", True)
        self.log("b", True, 101)
        due = 100 + progress.DAY
        self.assertEqual(self.report()["topics"][0]["due"], due)
        self.log("c", True, due)
        self.assertEqual(self.report(due)["topics"][0]["due"], due+3*progress.DAY)
        self.log("d", False, due+1)
        self.assertEqual(self.report(due+1)["topics"][0]["due"], due+601)
