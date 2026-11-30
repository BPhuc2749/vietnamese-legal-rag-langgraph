import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.hf_app import ensure_runtime_assets, is_missing_asset, predict
from app.hf_embeddings import SpaceEmbeddings
from app.graph.graph import build_graph
from tests.test_graph import fake_dependencies


class SpaceAssetTests(unittest.TestCase):
    def test_embedding_adapter_preserves_query_and_document_modes(self):
        calls = []

        def encode(texts, is_query):
            calls.append((texts, is_query))
            return [[float(len(text))] for text in texts]

        embeddings = SpaceEmbeddings(encode)
        self.assertEqual(embeddings.embed_query("abc"), [3.0])
        self.assertEqual(embeddings.embed_documents(["a", "bb"]), [[1.0], [2.0]])
        self.assertEqual(calls, [(["abc"], True), (["a", "bb"], False)])

    def test_complete_indexes_are_reused_without_download(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (
                "vector_store/bm25/bm25.pkl", "vector_store/bm25/documents.pkl",
                "vector_store/chroma/chroma.sqlite3", "vector_store/chroma/index/data.bin",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"existing index")
            with patch("huggingface_hub.HfApi", side_effect=AssertionError("Unexpected download")):
                ensure_runtime_assets(root)

    def test_lfs_pointer_is_not_treated_as_an_index(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.bin"
            path.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:test\n")
            self.assertTrue(is_missing_asset(path))

    def test_empty_hnsw_link_list_is_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "link_lists.bin"
            path.touch()
            self.assertFalse(is_missing_asset(path))

    def test_missing_local_indexes_fail_without_automatic_rebuild(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(FileNotFoundError, "Missing local indexes"):
                    ensure_runtime_assets(Path(directory))


class StandaloneGradioTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_graph_chat_works_without_backend_http(self):
        llm_patch, retrieval_patch = fake_dependencies()
        with llm_patch, retrieval_patch:
            with patch("app.models.graph_manager.graph_manager.get_graph", return_value=build_graph()):
                with patch("app.gradio_app.requests.post", side_effect=AssertionError("HTTP not allowed")):
                    replies = [text async for text in predict("Câu hỏi", [])]
                    history = [
                        {"role": "user", "content": "Câu hỏi"},
                        {"role": "assistant", "content": replies[-1]},
                    ]
                    followup = [text async for text in predict("Còn phân loại?", history)]
        self.assertIn("Nguồn tham khảo", replies[-1])
        self.assertIn("law.pdf", followup[-1])
        self.assertNotIn("[C1]", followup[-1])
