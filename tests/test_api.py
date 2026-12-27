import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

from fastapi.testclient import TestClient

from agents.decisions import requests_teaching
from service.api import create_app


class APITests(unittest.TestCase):
    def test_stateless_and_private(self):
        def run(text, state):
            self.assertEqual(state, {"messages": [], "local_only": True})
            state["messages"].append(text)
            return "Reply", {"user_intent": "TEACH_ME"}

        with TestClient(create_app(lambda: run, lambda: True)) as client:
            self.assertEqual(client.get("/ready").status_code, 200)
            for _ in range(2):
                response = client.post("/chat", json={"message": "private phrase"})
                self.assertEqual(response.json()["intent"], "TEACH_ME")
                self.assertIn("x-request-id", response.headers)
            metrics = client.get("/metrics").text
            self.assertIn('tutor_requests_total{intent="TEACH_ME",status="200"} 2.0', metrics)
            self.assertNotIn("private phrase", metrics)

    def test_home_opens_tutor(self):
        with TestClient(create_app(lambda: Mock())) as client:
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Petal", response.text)
            self.assertEqual(client.get("/docs").status_code, 200)
            self.assertEqual(client.get("/static/main.js").status_code, 200)

    def test_conversation(self):
        runner = Mock(return_value=("ok", {"user_intent": "TEACH_ME"}))
        turn = {"question": "Why?", "answer": "Because."}
        with TestClient(create_app(lambda: runner)) as client:
            payload = {"message": "Again", "mode": "teach", "history": [turn]}
            self.assertEqual(client.post("/conversation", json=payload).status_code, 200)
            runner.assert_called_once_with("Again", {"local_only": True, "mode": "teach",
                "messages": [("human", "Why?"), ("ai", "Because.")]})
            payload["history"] *= 4
            self.assertEqual(client.post("/conversation", json=payload).status_code, 422)

    def test_validation(self):
        runner = Mock()
        with TestClient(create_app(lambda: runner)) as client:
            for payload in ({}, {"message": "  "}, {"message": "a"*2001},
                            {"message": "private phrase", "model": "unknown"}):
                response = client.post("/chat", json=payload)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("private phrase", response.text)
        runner.assert_not_called()

    def test_unavailable_and_recovery(self):
        runner = Mock(side_effect=[TimeoutError(), ConnectionError("private phrase"),
                                   ("ok", {"user_intent": "EVALUATE_ME"})])
        with TestClient(create_app(lambda: runner, lambda: False)) as client:
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/ready").status_code, 503)
            for code in (504, 503, 200):
                response = client.post("/chat", json={"message": "private phrase"})
                self.assertEqual(response.status_code, code)
                self.assertNotIn("private phrase", response.text)

    def test_busy(self):
        started, release = Event(), Event()

        def run(text, state):
            started.set()
            release.wait(5)
            return "reply", {"user_intent": "EVALUATE_ME"}

        with TestClient(create_app(lambda: run)) as client, ThreadPoolExecutor(1) as pool:
            first = pool.submit(client.post, "/chat", json={"message": "one"})
            try:
                self.assertTrue(started.wait(3))
                response = client.post("/chat", json={"message": "two"})
                self.assertEqual(response.status_code, 429)
                self.assertEqual(response.headers["Retry-After"], "2")
            finally:
                release.set()
            self.assertEqual(first.result().status_code, 200)

    def test_teaching_commands(self):
        for text in ("Explain expected value", " Please teach me variance", "Walk me through it"):
            self.assertTrue(requests_teaching(text))
        for text in ("I can explain this", "Explaining variance", "Expected value is 3.5"):
            self.assertFalse(requests_teaching(text))
