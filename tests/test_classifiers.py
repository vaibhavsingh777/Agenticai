import json
import unittest
from pathlib import Path

from scripts.benchmark_version import MANIFEST
from scripts.eval_retrieval import digest
from scripts.track import classifier_records
from training.data import PAIRS, examples


class ClassifierTests(unittest.TestCase):
    def test_training_and_review(self):
        rows = examples()
        self.assertEqual(len(rows), 64)
        self.assertEqual(sum(r["has_gap"] for r in rows), 32)
        review = json.loads(Path("results/training-review.json").read_text())
        self.assertEqual(review["train_sha256"], digest(PAIRS))
        self.assertCountEqual(review["disagreements"], [
            r["id"] for r in rows if review["correct"][r["id"]] == r["has_gap"]])

    def test_predictions_and_threshold(self):
        data = json.loads(Path("results/classifier-dev.json").read_text())
        manifest = json.loads(MANIFEST.read_text())
        runs = list(classifier_records(data, manifest))
        self.assertEqual({r[0]["variant"] for r in runs},
                         {"length", "tfidf", "frozen", "tuned-42", "tuned-123", "tuned-456"})
        row = data["results"]["tfidf"]["predictions"][0]
        row["predicted_gap"] = not row["predicted_gap"]
        with self.assertRaises(ValueError):
            list(classifier_records(data, manifest))
