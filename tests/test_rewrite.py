import json
import unittest
from pathlib import Path

from retriever.rewrite import interleave, promote
from scripts.eval_rewrite import FRESH, QUERIES, SPLITS
from scripts.eval_retrieval import digest, score, summarize


class RewriteTests(unittest.TestCase):
    def test_interleave(self):
        self.assertEqual(interleave([1, 2, 3], [1, 4, 2, 5]), [1, 4, 2, 5])
        self.assertEqual(interleave([], [3, 3, 2]), [3, 2])

    def test_invalid_selection_preserves_order(self):
        for value in ("0", "-1", "3", "First", ""):
            self.assertEqual(promote([1, 2], value), [1, 2])

    def test_report(self):
        report = json.loads(Path("results/rewrite.json").read_text())
        original = json.loads(Path("results/networking.json").read_text())
        self.assertEqual(report["predictions"]["dense"][:54], original["predictions"]["dense"])
        lines = []
        for path in (QUERIES, FRESH):
            self.assertEqual(digest(path), report["inputs"][str(path)])
            lines.extend(path.read_text().splitlines())
        self.assertEqual(len(lines), 63)
        for method, rows in report["predictions"].items():
            for i, (line, row) in enumerate(zip(lines, rows, strict=True), 1):
                gold, query = line.split("\t")
                record = report["expansions"][query]
                if method == "rerank":
                    self.assertIn(record["selection"], list("12345678"))
                    order = promote(record["shortlist"], record["selection"])
                    self.assertEqual(order[:4], row["retrieved"])
                self.assertEqual(row, score(dict(id=i, pages=gold.split(",")), row["retrieved"]))
            for split, part in SPLITS.items():
                self.assertEqual(summarize(rows[part]), report["metrics"][split][method])
