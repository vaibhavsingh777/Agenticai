import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from service.api import create_app
from service.concepts import build
from service.diagnostic import grade, items, next_item


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        pages = {("a", 1): "Protocol stack Transport layer TCP UDP DNS",
                 ("b", 2): "Routing HTTP IP address Congestion control Flow control"}
        self.graph = build("course", pages)
        self.graph["items"] = items(self.graph, pages)

    def test_advance_or_review(self):
        for correct, expected in [(False, "Transport layer"), (True, "Flow control")]:
            item = next_item(self.graph, {"TCP": correct})
            self.assertEqual(item["question"], self.graph["items"][expected]["question"])
        self.assertIsNone(next_item(self.graph, {"TCP": True, "UDP": False, "DNS": True}))

    def test_generic_cloze(self):
        pages = {("doc", 3): "The standard unit for electric current is the ampere."}
        graph = dict(curated=False, nodes=[dict(label="ampere", refs=[dict(document="doc", page=3)])])
        item = items(graph, pages)["ampere"]
        self.assertNotIn("ampere", item["question"])
        self.assertIn("ampere", item["excerpt"])

    def test_round_trip(self):
        with patch("service.library.graph_for", return_value=self.graph), TestClient(create_app(lambda: None)) as client:
            path = "/courses/course/diagnostic"
            attempts = []
            for label in ("TCP", "Transport layer", "Protocol stack"):
                result = client.post(path, json={"focus": "TCP", "attempts": attempts}).json()
                q = result["question"]
                self.assertIn(label, q["choices"])
                self.assertNotIn("explanation", q)
                self.assertTrue(grade(self.graph, q["id"], label)["correct"])
                attempts.append(dict(id=q["id"], choice=next(c for c in q["choices"] if c != label)))
            done = client.post(path, json={"attempts":attempts}).json()
            self.assertIsNone(done["question"])
            self.assertEqual(done["review"], "Protocol stack")
            self.assertEqual(client.post(path, json={"attempts":attempts[:1]*2}).status_code, 422)


class EvidenceTests(unittest.TestCase):
    def generic(self, text, *labels):
        graph = dict(curated=False, nodes=[dict(label=k, refs=[1]) for k in labels])
        return items(graph, {("doc", 2): text})

    def test_skip_weak_or_repeated_context(self):
        for text in ("ampere • unrelated text about electric current goes here",
                     "An ampere is an ampere in any system of units.",
                     "Read more about current at https://example.org/ampere"):
            self.assertFalse(self.generic(text, "ampere"))

    def test_skip_ambiguous_prompt(self):
        text = "The example unit in this table is volt. The example unit in this table is ampere."
        self.assertFalse(self.generic(text, "volt", "ampere"))

    def test_prefer_explanation_over_list(self):
        graph = dict(curated=True, nodes=[dict(label="TCP", refs=[1])])
        pages = {("doc", 2): "TCP UDP IP HTTP " * 20,
                 ("doc", 3): "TCP provides a reliable byte stream."}
        self.assertEqual(items(graph, pages)["TCP"]["ref"]["page"], 3)
