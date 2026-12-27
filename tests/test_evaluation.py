import unittest

from agents.decisions import is_pass, parse_intent
from scripts.eval_critic import evaluate, metrics
from evaluation.dataset import load_cases

CASES = load_cases("baseline")


class Decisions(unittest.TestCase):
    def test_pass(self):
        for text in ["PASS", " pass.\n", "Pass"]:
            self.assertTrue(is_pass(text))
        for text in ["", "PASS, but incorrect", "PASS. Actually wrong", "PASSAGE"]:
            self.assertFalse(is_pass(text))

    def test_router(self):
        self.assertEqual(parse_intent(" teach_me\n"), "TEACH_ME")
        for text in ["", "EVALUATE_ME", "NOT_TEACH_ME", "TEACH_ME or EVALUATE_ME"]:
            self.assertEqual(parse_intent(text), "EVALUATE_ME")

    def test_metrics(self):
        replies = iter(["PASS.", "PASS, but wrong", "Missing weights", "pass"])
        rows = evaluate(lambda state: {"analyst_feedback": next(replies)}, CASES[:4])
        self.assertEqual(metrics(rows), {
            "tp": 1, "fp": 1, "tn": 1, "fn": 1, "accuracy": .5,
            "precision": .5, "recall": .5, "f1": .5, "false_positive_rate": .5,
        })

    def test_all_pass(self):
        rows = evaluate(lambda state: {"analyst_feedback": "PASS"}, CASES)
        scores = metrics(rows)
        self.assertEqual(scores["fn"], 8)
        self.assertEqual(scores["precision"], 0)
        self.assertEqual(scores["accuracy"], .5)

    def test_empty_response_is_not_a_correct_gap_prediction(self):
        with self.assertRaises(ValueError):
            evaluate(lambda state: {"analyst_feedback": "  "}, CASES)
