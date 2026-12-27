import unittest
from collections import defaultdict

from evaluation.dataset import load_cases
from scripts.eval_retrieval import score, summarize


class RetrievalTests(unittest.TestCase):
    def test_split_integrity(self):
        dev, test = load_cases("dev"), load_cases("test")
        self.assertEqual((len(dev), len(test)), (32, 16))
        self.assertEqual(len(load_cases("baseline")), 16)
        self.assertFalse({c["topic"] for c in dev} & {c["topic"] for c in test})
        pairs = defaultdict(list)
        self.assertEqual(len({c["id"] for c in dev + test}), 48)
        for case in dev + test:
            pairs[case["topic"]].append(case["has_gap"])
            self.assertTrue(all(1 <= p <= 48 for p in case["pages"]))
        for labels in pairs.values():
            self.assertCountEqual(labels, [True, False])

    def test_chunk_rank_and_exclusions(self):
        case = {"id": "example", "pages": [2, 3]}
        rows = [score(case, [1, 1, 3, 2]), score(case, [None, 1, 1, 4, 2]),
                score(dict(case, pages=[]), [2])]
        result = summarize(rows)
        self.assertEqual(result["supported"], 2)
        self.assertEqual(result["hit@2"], 0)
        self.assertEqual(result["hit@4"], .5)
        self.assertAlmostEqual(result["mrr@4"], 1/6)
        self.assertIsNone(summarize(rows[-1:])["hit@1"])
