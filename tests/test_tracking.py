import json
import unittest
from pathlib import Path

from scripts.benchmark_version import MANIFEST
from scripts.evidence import alignment, audit
from scripts.track import DEFAULT, records


class BenchmarkTests(unittest.TestCase):
    def test_version_and_import(self):
        manifest = json.loads(MANIFEST.read_text())
        rows = [record for path in DEFAULT for record in records(path, manifest)]
        self.assertEqual(len(rows), 20)
        self.assertTrue(all(p["split"] != "test" for p, _, _ in rows))
        with self.assertRaises(ValueError):
            list(records(DEFAULT[0], dict(manifest, index_sha256="changed")))

    def test_agreement_uses_one_based_reference(self):
        previous = [dict(id="x", retrieved=[5, 8], gold=[8])]
        current = [dict(id="x", evidence=2)]
        self.assertEqual(alignment(current, previous)["metrics"]["matches"], 1)
        current[0]["evidence"] = 0
        self.assertIsNone(alignment(current, previous)["metrics"]["match_per_citation"])
        current[0]["evidence"] = 3
        with self.assertRaises(ValueError):
            alignment(current, previous)

    def test_reproduce_saved_evidence(self):
        self.assertEqual(audit(), json.loads(Path("results/evidence-dev.json").read_text()))
