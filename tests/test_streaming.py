import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import deps
from app.api.v1.api_router import api_router
from app.graph.graph import build_graph
from tests.test_graph import fake_dependencies


class APITests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(api_router, prefix="/api/v1")
        app.dependency_overrides[deps.get_graph] = build_graph
        self.client = TestClient(app)

    def test_sse_stream_contains_complete_answer_and_sources(self):
        llm_patch, retrieval_patch = fake_dependencies()
        with llm_patch, retrieval_patch:
            response = self.client.post("/api/v1/chat/streaming", json={"query": "Câu hỏi"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        events = [
            json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ")
        ]
        answer = next(event for event in events if event["type"] == "answer")
        self.assertEqual(answer["final_answer"], "Dữ liệu cá nhân gồm hai nhóm.")
        self.assertEqual(answer["citations"][0]["chunk_id"], "C1")
        self.assertEqual(answer["metadata"]["retrieval_count"], 2)
        self.assertEqual(answer["metadata"]["context_count"], 1)
        self.assertEqual(events[-1]["type"], "done")

    def test_stream_input_validation(self):
        for payload in (
            {"query": " "},
            {"query": "Question", "chat_history": [{"role": "system", "content": "x"}]},
        ):
            with self.subTest(payload=payload):
                response = self.client.post("/api/v1/chat/streaming", json=payload)
                self.assertEqual(response.status_code, 422)

    def test_only_streaming_chat_is_exposed_and_documented_as_sse(self):
        response = self.client.post("/api/v1/chat/", json={"query": "Question"})
        self.assertEqual(response.status_code, 404)
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertEqual(set(paths), {"/api/v1/chat/streaming"})
        content = paths["/api/v1/chat/streaming"]["post"]["responses"]["200"]["content"]
        self.assertEqual(set(content), {"text/event-stream"})

    def test_stream_error_does_not_expose_internal_details(self):
        async def broken_retrieval(query):
            raise RuntimeError("private internal failure")

        llm_patch, retrieval_patch = fake_dependencies()
        with llm_patch, retrieval_patch:
            with patch("app.loader.hybrid_retriever.retrieve_async", broken_retrieval):
                with self.assertLogs("app.graph.chat_service", level="ERROR"):
                    response = self.client.post(
                        "/api/v1/chat/streaming", json={"query": "Question"}
                    )
        self.assertNotIn("private internal failure", response.text)
        events = [json.loads(line[6:]) for line in response.text.splitlines()
                  if line.startswith("data: ")]
        self.assertEqual(events[-1]["type"], "error")

    def test_gemini_busy_and_quota_errors_have_distinct_messages(self):
        from app.graph.chat_service import error_message

        busy = RuntimeError("internal upstream details")
        busy.code = 503
        quota = RuntimeError("internal upstream details")
        quota.code = 429
        self.assertIn("quá tải", error_message(busy))
        self.assertIn("quota", error_message(quota))
        self.assertNotIn("quota", error_message(busy))
