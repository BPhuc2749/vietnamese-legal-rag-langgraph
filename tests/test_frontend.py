import unittest

from app.gradio_app import format_history, render_answer


class FrontendTests(unittest.TestCase):
    def test_sources_hide_internal_ids_and_remove_duplicate_titles(self):
        text = render_answer({
            "final_answer": "Theo Điều 2, dữ liệu cá nhân là thông tin nhận dạng.",
            "citations": [
                {"chunk_id": "C1", "title": "law.pdf, Điều 2, trang 1"},
                {"chunk_id": "C2", "title": "law.pdf, Điều 2, trang 1"},
            ],
            "metadata": {"processing_time": 4.5},
        })
        self.assertNotIn("[C1]", text)
        self.assertNotIn("[C2]", text)
        self.assertEqual(text.count("law.pdf, Điều 2, trang 1"), 1)
        self.assertIn("4.5s", text)

    def test_second_question_history_keeps_text_from_gradio_blocks(self):
        history = [
            {"role": "user", "content": [{"type": "text", "text": "Dữ liệu cá nhân là gì?"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "Thông tin nhận dạng."}]},
        ]
        self.assertEqual(format_history(history), [
            {"role": "user", "content": "Dữ liệu cá nhân là gì?"},
            {"role": "assistant", "content": "Thông tin nhận dạng."},
        ])
