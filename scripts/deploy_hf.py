"""Publish the runtime to the existing Gradio Space, preserving index assets.

Preview by default: python scripts/deploy_hf.py
Deploy explicitly: python scripts/deploy_hf.py --upload
Authentication uses huggingface_hub's cached login or HF_TOKEN.
"""

import argparse
from pathlib import Path

from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi

ROOT = Path(__file__).resolve().parents[1]
SPACE_ID = "BPhuc/vietnamese-legal-rag-langgraph"
REMOVED_MODULES = (
    "app/graph/router.py",
    "app/graph/nodes/review_node.py",
    "app/graph/nodes/web_search_node.py",
    "app/retrieval/tavily_retriever.py",
    "app/schemas/review.py",
    "app/schemas/web_search.py",
    "app/prompts/review.md",
)


def space_readme() -> bytes:
    return ("---\n"
            "title: Vietnamese Legal RAG\n"
            "emoji: ⚖️\ncolorFrom: blue\ncolorTo: indigo\n"
            "sdk: gradio\nsdk_version: 6.26.0\napp_file: app.py\n"
            'python_version: "3.12.12"\npinned: false\n---\n\n'
            "# Vietnamese Legal RAG\n\n"
            "Gradio calls the shared LangGraph core directly; no Dockerfile or "
            "separate FastAPI server is used by this Space.\n\n"
            "Flow: memory + question → query planning (1–3 queries) → "
            "Chroma/BM25 retrieval → FlashRank → grounded answer with sources.\n\n"
            "Each query retrieves 8 dense and 8 BM25 candidates, deduplicates, "
            "reranks the entire pool and selects up to 8 chunks. No web search or review node.\n\n"
            "GOOGLE_API_KEY is supplied through Space Secrets. Existing published "
            "indexes are reused; no automatic ingestion/rebuild.\n\n"
            "Source and Docker local setup: "
            "[GitHub](https://github.com/BPhuc2749/vietnamese-legal-rag-langgraph).\n\n"
            "This research prototype may use incomplete or draft documents. "
            "Verify the cited source and its legal status.\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    files = [ROOT / "app.py", ROOT / "requirements.hf.txt"]
    files += sorted(path for path in (ROOT / "app").rglob("*")
                    if path.is_file() and path.suffix in (".py", ".md"))
    # An explicit allowlist: never upload .env, data, indexes or benchmark details.
    operations = [CommitOperationAdd(
        path_in_repo=path.relative_to(ROOT).as_posix(), path_or_fileobj=str(path)
    ) for path in files]
    operations += [
        CommitOperationAdd(path_in_repo="requirements.txt", path_or_fileobj=(ROOT / "requirements.hf.txt").read_bytes()),
        CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=space_readme()),
    ]
    print(f"Runtime files: {len(operations)}; no .env/data/index upload.")
    if not args.upload:
        print("Preview only. Add --upload to publish to " + SPACE_ID)
        return

    api = HfApi()
    info = api.space_info(SPACE_ID)
    if info.sdk != "gradio":
        raise RuntimeError("Expected the existing Space to use Gradio SDK.")
    remote_files = set(api.list_repo_files(SPACE_ID, repo_type="space"))
    if "vector_store/chroma/chroma.sqlite3" not in remote_files:
        raise RuntimeError("Existing Space indexes are missing; refusing to publish.")
    if "GOOGLE_API_KEY" not in api.get_space_secrets(SPACE_ID):
        raise RuntimeError("Configure GOOGLE_API_KEY in Space Secrets before publishing.")
    operations += [CommitOperationDelete(path_in_repo=name)
                   for name in REMOVED_MODULES if name in remote_files]
    result = api.create_commit(
        repo_id=SPACE_ID, repo_type="space", operations=operations,
        parent_commit=info.sha,
        commit_message="feat: deploy simplified RAG with standalone Gradio",
    )
    # Preserve hardware. Only update non-secret runtime configuration.
    variables = api.get_space_variables(SPACE_ID)
    for key, value in {"RETRIEVAL_TOP_K": "8", "CONTEXT_TOP_K": "8",
                       "RETRIEVAL_WORKERS": "1"}.items():
        if key not in variables or variables[key].value != value:
            api.add_space_variable(SPACE_ID, key, value)
    print("Published:", result.commit_url)


if __name__ == "__main__":
    main()
