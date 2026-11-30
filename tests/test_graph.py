import importlib
import unittest
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import RunnableLambda

from app.graph.graph import build_graph
from app.schemas.planning import QueryPlan
from app.state.state import create_initial_state


class FakeLLM:
    def with_structured_output(self, schema, **kwargs):
        if schema is QueryPlan:
            return RunnableLambda(lambda prompt: QueryPlan(
                resolved_question="Dữ liệu cá nhân là gì và có những loại nào?",
                queries=[
                    {"topic": "Khái niệm", "query": "Dữ liệu cá nhân là gì?"},
                    {"topic": "Phân loại", "query": "Các loại dữ liệu cá nhân"},
                ],
            ))
        model = FakeListChatModel(responses=[
            '{"final_answer":"Dữ liệu cá nhân gồm hai nhóm.",'
            '"citation_ids":["C1"]}'
        ])
        return model | JsonOutputParser()


class FakeRetriever:
    def __init__(self, empty=False):
        self.empty = empty

    async def retrieve_async(self, query):
        if self.empty:
            return []
        return [Document(page_content="Bằng chứng về dữ liệu cá nhân.", metadata={
            "document": "law.pdf", "article": "Điều 1", "page_start": 1,
        })]


def fake_dependencies(empty=False):
    planning = importlib.import_module("app.graph.nodes.planning_node")
    return (
        patch.object(planning.model_manager, "get_llm", return_value=FakeLLM()),
        patch("app.loader.hybrid_retriever", FakeRetriever(empty)),
    )


class GraphTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_graph_streams_and_deduplicates_without_api(self):
        llm_patch, retrieval_patch = fake_dependencies()
        with llm_patch, retrieval_patch:
            updates = []
            custom = []
            async for mode, data in build_graph().astream(
                create_initial_state("Câu hỏi", []),
                stream_mode=["updates", "custom"],
            ):
                if mode == "updates":
                    updates.extend(data)
                    if "answer" in data:
                        answer = data["answer"]
                    if "retrieval" in data:
                        self.assertEqual(len(data["retrieval"]["context"]), 1)
                else:
                    custom.append(data)
        self.assertEqual(updates, ["query_planning", "retrieval", "answer"])
        self.assertEqual(answer["citations"][0].document, "law.pdf")
        text = "".join(event["text"] for event in custom)
        self.assertEqual(text, answer["final_answer"])

    async def test_empty_context_returns_without_answer_llm_call(self):
        llm_patch, retrieval_patch = fake_dependencies(empty=True)
        with llm_patch, retrieval_patch:
            result = await build_graph().ainvoke(create_initial_state("Question", []))
        self.assertEqual(result["citations"], [])
        self.assertIn("Chưa có đủ căn cứ", result["final_answer"])
