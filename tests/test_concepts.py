import unittest
from unittest.mock import patch

from service.concepts import build


class ConceptTests(unittest.TestCase):
    def test_prerequisite_and_sources(self):
        graph = build("network", {("a", 1): "Protocol stack Transport layer TCP UDP DNS",
                                  ("b", 2): "Routing HTTP IP address Congestion control"})
        self.assertIn(dict(source="TCP", target="Congestion control",
                           basis="syllabus suggestion"), graph["edges"])
        tcp = next(n for n in graph["nodes"] if n["label"] == "TCP")
        self.assertEqual(tcp["refs"], [{"document": "a", "page": 1}])

    @patch("service.concepts.phrases", return_value=["matrix", "vector", "basis"])
    def test_sequence(self, _):
        graph = build("math", {("a", 1): "Matrix vector", ("b", 3): "Basis"})
        self.assertEqual([e["basis"] for e in graph["edges"]], ["shared pages", "reading order"])
        self.assertFalse(graph["curated"])
