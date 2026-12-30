import json
import unittest
from pathlib import Path

from scripts.eval_networking import QUERIES, queries
from scripts.eval_retrieval import digest, score, summarize


class NetworkingReportTests(unittest.TestCase):
    def test_paired_report(self):
        data = json.loads(Path("results/networking.json").read_text())
        self.assertEqual(data["query_sha256"], digest(QUERIES))
        gold = [keys for keys, _ in queries()]
        self.assertEqual(len(gold), 54)
        self.assertEqual(gold[:27], gold[27:])
        for method in ("dense", "bm25", "hybrid"):
            rows = data["predictions"][method]
            self.assertEqual(len(rows), len(gold))
            for i, row in enumerate(rows):
                self.assertEqual(row, score(dict(id=i+1, pages=gold[i]), row["retrieved"]))
            self.assertEqual(data["direct"][method], summarize(rows[:27]))
            self.assertEqual(data["paraphrase"][method], summarize(rows[27:]))
            self.assertEqual(data["metrics"][method], summarize(rows))
