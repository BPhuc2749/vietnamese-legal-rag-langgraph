"""Standalone Gradio runtime for Hugging Face Spaces (no backend server)."""

import atexit
import os
from pathlib import Path

from app.gradio_app import create_demo, format_history, render_answer


def is_missing_asset(path: Path) -> bool:
    if not path.is_file():
        return True
    # HNSW can legitimately store an empty link list in a small index.
    if path.stat().st_size == 0:
        return path.name != "link_lists.bin"
    with path.open("rb") as file:
        return file.read(80).startswith(b"version https://git-lfs.github.com/spec/")


def ensure_runtime_assets(root: Path) -> None:
    """Reuse local indexes or materialize the indexes already hosted by the Space."""
    required = [root / name for name in (
        "vector_store/bm25/bm25.pkl", "vector_store/bm25/documents.pkl",
        "vector_store/chroma/chroma.sqlite3",
    )]
    binaries = list((root / "vector_store/chroma").glob("*/*.bin"))
    if binaries and not any(is_missing_asset(path) for path in required + binaries):
        return

    repo_id = os.getenv("SPACE_ID") or os.getenv("HF_SPACE_ID")
    if not repo_id:
        raise FileNotFoundError("Missing local indexes. Reuse existing indexes; do not rebuild automatically.")
    from huggingface_hub import HfApi, hf_hub_download

    files = [name for name in HfApi().list_repo_files(repo_id, repo_type="space")
             if name.startswith("vector_store/")]
    if not files:
        raise FileNotFoundError("The Space has no published vector_store assets.")
    for filename in files:
        if is_missing_asset(root / filename):
            hf_hub_download(
                repo_id=repo_id, repo_type="space", filename=filename,
                local_dir=root, force_download=True,
            )
    if any(is_missing_asset(path) for path in required):
        raise FileNotFoundError("Could not materialize all required index assets.")


async def predict(message, history):
    from app.graph.chat_service import stream_chat
    from app.models.graph_manager import graph_manager
    from app.schemas.chat import ChatRequest

    request = ChatRequest(query=message, chat_history=format_history(history))
    answer = ""
    async for event in stream_chat(request, graph_manager.get_graph()):
        kind = event["type"]
        if kind == "status":
            yield f"*{event['text']}*"
        elif kind == "answer_delta":
            answer += event["text"]
            yield answer
        elif kind == "answer":
            yield render_answer(event)
        elif kind == "error":
            yield event["text"]
            return


def launch() -> None:
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    zero_gpu = os.getenv("SPACES_ZERO_GPU", "").lower() in ("1", "true")
    embedding_model = None
    if zero_gpu:
        # Import Spaces before loading Torch/CUDA models.
        import spaces

        os.environ.setdefault("EMBEDDING_DEVICE", "cuda")
        from app.hf_embeddings import zero_gpu_embeddings

        embedding_model = zero_gpu_embeddings()
    else:
        os.environ.setdefault("EMBEDDING_DEVICE", "cpu")
    ensure_runtime_assets(root)

    from app.loader import close_application, load_application
    from app.models.graph_manager import graph_manager

    load_application(embedding_model=embedding_model)
    graph_manager.load_graph()
    atexit.register(close_application)
    demo = create_demo(predict)
    demo.queue(default_concurrency_limit=1, max_size=8)
    demo.launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")))
