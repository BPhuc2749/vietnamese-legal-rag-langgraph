import unittest

from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from app.schemas.planning import QueryPlan
from app.state.state import create_initial_state


class PlanningTests(unittest.TestCase):
    def test_queries_are_trimmed_and_deduplicated(self):
        plan = QueryPlan(
            resolved_question=" Câu hỏi đầy đủ ",
            queries=[
                {"topic": "Khái niệm", "query": " Dữ liệu cá nhân là gì? "},
                {"topic": "Trùng", "query": "dữ liệu cá nhân là gì?"},
            ],
        )
        self.assertEqual(len(plan.queries), 1)
        self.assertEqual(plan.resolved_question, "Câu hỏi đầy đủ")

    def test_query_count_and_blank_queries_are_rejected(self):
        for queries in ([], [{"topic": "A", "query": "x"}] * 4,
                        [{"topic": "A", "query": " "}]):
            with self.subTest(queries=queries), self.assertRaises(ValidationError):
                QueryPlan(resolved_question="Question", queries=queries)

    def test_memory_keeps_six_recent_messages(self):
        messages = [HumanMessage(content=str(i)) for i in range(10)]
        state = create_initial_state("Question", messages)
        self.assertEqual(state["chat_history"], messages[-6:])
