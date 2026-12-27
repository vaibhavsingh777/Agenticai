import json
import unittest
from unittest.mock import Mock

from agents.critic.structured import parse, review
from scripts.eval_structured import summary


class StructuredTests(unittest.TestCase):
    def test_valid_decision_ignores_prose(self):
        raw = '{"verdict":"GAP","reason":"Does not PASS","evidence":1}'
        self.assertEqual(parse(raw, 1).verdict, "GAP")

    def test_invalid_output(self):
        valid = dict(verdict="PASS", reason="Correct.", evidence=0)
        for fields in ({"verdict": "OK"}, {"evidence": 1}, {"evidence": -1},
                       {"evidence": "0"}, {"reason": "  "}, {"extra": True}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                parse(json.dumps({**valid, **fields}), 0)
        with self.assertRaises(ValueError):
            parse("PASS", 4)

    def test_guidance_only_changes_system_message(self):
        client = Mock()
        for guided in (False, True):
            review(client, "model", "answer", ["first", "second"], guided)
        a, b = [call.kwargs.copy() for call in client.chat.call_args_list]
        system_a, user_a = a.pop("messages")
        system_b, user_b = b.pop("messages")
        self.assertEqual(a, b)
        self.assertEqual(user_a, user_b)
        self.assertNotEqual(system_a, system_b)
        self.assertEqual(json.loads(user_a["content"])["passages"]["2"], "second")

    def test_abstention_is_neither_pass_nor_gap(self):
        skipped = [dict(verdict=v, predicted_gap=None, has_gap=False)
                   for v in ("UNCERTAIN", "INVALID")]
        self.assertIsNone(summary(skipped)["decided"])
        result = summary(skipped + [dict(verdict="GAP", predicted_gap=True, has_gap=True)])
        self.assertEqual(result["coverage"], 1/3)
        self.assertEqual(result["invalid"], 1)
        self.assertEqual(result["uncertain"], 1)
        self.assertEqual(result["correct_total"], 1)
        self.assertEqual(result["decided"]["tn"], 0)

    def test_adapter_preserves_verdict_and_defers_invalid_output(self):
        from agents.critic.experimental import assess
        client = Mock()
        response = client.chat.return_value.message
        response.content = '{"verdict":"GAP","reason":"PASS","evidence":0}'
        self.assertEqual(assess(client, "model", "text", [])["analyst_verdict"], "GAP")
        response.content = "invalid"
        self.assertEqual(assess(client, "model", "text", [])["analyst_verdict"], "UNCERTAIN")
