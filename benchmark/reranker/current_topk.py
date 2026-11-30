"""Top-k evaluation of the current 8+8 retrieval, on the historical dataset.

No Query Planning, answer generation, LLM judge, or Gemini API calls.
Run from the repository root: python -m benchmark.reranker.current_topk
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from benchmark.reranker.compare_rerankers import (
    REPO_ROOT,
    collect_environment,
    load_flashrank,
    load_json,
    rerank_flashrank,
    sha256_file,
    sha256_text,
    validate_and_prepare,
)
from benchmark.reranker.topk_sensitivity import aggregate_metrics, calculate_metrics

HISTORICAL_SUMMARY = REPO_ROOT / "benchmark/reranker/results/comparison/summary.json"
RESULTS_DIR = REPO_ROOT / "benchmark/reranker/results/current_topk"
RETRIEVAL_K = 8


def write_json(path: Path, payload) -> None:
    """Fail rather than overwrite any existing result."""
    with path.open("x", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)


def historical_rows(limit: int | None):
    # The existing validator checks ID/order/question/ground_truth/evidence.
    rows, validation = validate_and_prepare(limit)
    previous = load_json(HISTORICAL_SUMMARY)
    expected_hash = previous["input_validation"]["dataset_sha256"]
    if validation["dataset_sha256"] != expected_hash:
        raise ValueError("Dataset differs from the historical benchmark, including labels.")
    if validation["dataset_rows"] != previous["evaluated_queries"]:
        raise ValueError("Dataset size differs from the historical benchmark.")
    return rows, validation


def latency_summary(values: list[float]) -> dict:
    return {
        "total_seconds": sum(values),
        "mean_seconds": statistics.fmean(values),
        "median_seconds": statistics.median(values),
        "min_seconds": min(values),
        "max_seconds": max(values),
    }


def prepare_retrievers():
    # Only local embedding + indexes. Do not call ModelManager.load_models(),
    # which also constructs a Gemini client and loads an extra reranker.
    from langchain_huggingface import HuggingFaceEmbeddings

    from app.config import settings
    from app.models.model_manager import ModelManager
    from app.retrieval.bm25_manager import BM25Manager
    from app.retrieval.chroma_manager import ChromaManager

    manager = ModelManager()
    manager.embedding_model = HuggingFaceEmbeddings(model_name=settings.embedding_model)
    chroma = ChromaManager(manager)
    if not chroma.count():
        raise ValueError("Chroma index is empty. This benchmark never rebuilds indexes.")
    bm25 = BM25Manager()
    bm25.load()
    return chroma, bm25, settings.embedding_model


def retrieve_rows(rows: list[dict]) -> tuple[list[dict], list[float], str]:
    from app.retrieval.documents import merge_candidates

    chroma, bm25, embedding_model = prepare_retrievers()
    outputs = []
    latencies = []
    for position, row in enumerate(rows, 1):
        started = perf_counter()
        dense = chroma.similarity_search(row["query"], k=RETRIEVAL_K)
        sparse = bm25.search(row["query"], k=RETRIEVAL_K)
        documents = merge_candidates(dense, sparse)
        latency = perf_counter() - started
        if not documents:
            raise ValueError(f"No candidates for question {row['question_id']}.")
        candidates = [
            {
                "candidate_id": f"q{row['question_id']}_c{index:03d}",
                "content": doc.page_content,
                "content_sha256": sha256_text(doc.page_content),
                "metadata": dict(doc.metadata),
            }
            for index, doc in enumerate(documents)
        ]
        outputs.append({
            **row,
            "candidates": candidates,
            "candidate_fingerprint": sha256_text(json.dumps(
                candidates, ensure_ascii=False, sort_keys=True
            )),
            "dense_count": len(dense),
            "bm25_count": len(sparse),
            "retrieval_seconds": latency,
        })
        latencies.append(latency)
        print(f"[retrieve] {position}/{len(rows)} candidates={len(candidates)}", flush=True)
    return outputs, latencies, embedding_model


def reused_rows(path: Path, expected_rows: list[dict], dataset_hash: str):
    payload = load_json(path)
    if payload["dataset_sha256"] != dataset_hash or payload["retrieval_k_per_source"] != RETRIEVAL_K:
        raise ValueError("Saved candidates use a different dataset or retrieval budget.")
    rows = payload["queries"]
    if len(rows) != len(expected_rows):
        raise ValueError("Saved candidates have a different question count.")
    for row, expected in zip(rows, expected_rows, strict=True):
        for key in ("question_id", "query", "evidence", "expected_documents"):
            if row[key] != expected[key]:
                raise ValueError(f"Saved candidate field differs: {key}.")
        candidates = row["candidates"]
        if not candidates or len(candidates) > 2 * RETRIEVAL_K:
            raise ValueError("Invalid saved candidate count.")
        for candidate in candidates:
            if sha256_text(candidate["content"]) != candidate["content_sha256"]:
                raise ValueError("Saved candidate content was changed.")
        fingerprint = sha256_text(json.dumps(candidates, ensure_ascii=False, sort_keys=True))
        if fingerprint != row["candidate_fingerprint"]:
            raise ValueError("Saved candidate fingerprint was changed.")
    return rows, payload["embedding_model"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="Optional smoke-test subset of the same dataset.")
    parser.add_argument("--top-k", type=int, nargs="+", default=[4, 5, 6, 8])
    parser.add_argument("--candidates", type=Path, help="Reuse candidates.json from a previous new run.")
    parser.add_argument("--output-dir", type=Path, help="Must be a new directory.")
    args = parser.parse_args()
    top_k_values = sorted(set(args.top_k))
    if any(k < 1 or k > 2 * RETRIEVAL_K for k in top_k_values):
        parser.error("--top-k must be between 1 and 16.")

    # Avoid exporting test inputs/context to tracing services.
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    started = perf_counter()
    rows, validation = historical_rows(args.limit)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output_dir = args.output_dir or RESULTS_DIR / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    print(f"Validated {len(rows)}/{validation['dataset_rows']} historical questions.", flush=True)

    retrieval_started = perf_counter()
    if args.candidates:
        rows, embedding_model = reused_rows(args.candidates, rows, validation["dataset_sha256"])
        retrieval_latencies = []
    else:
        rows, retrieval_latencies, embedding_model = retrieve_rows(rows)
    retrieval_phase_seconds = perf_counter() - retrieval_started
    candidates_path = output_dir / "candidates.json"
    write_json(candidates_path, {
        "dataset_sha256": validation["dataset_sha256"],
        "retrieval_k_per_source": RETRIEVAL_K,
        "embedding_model": embedding_model,
        "queries": rows,
    })

    model, load_seconds, configuration = load_flashrank()
    warmup_started = perf_counter()
    rerank_flashrank(model, rows[0]["query"], rows[0]["candidates"])
    warmup_seconds = perf_counter() - warmup_started
    metrics_by_k = {k: [] for k in top_k_values}
    counts_by_k = {k: [] for k in top_k_values}
    rerank_latencies = []
    query_outputs = []
    for position, row in enumerate(rows, 1):
        query_started = perf_counter()
        ranking = rerank_flashrank(model, row["query"], row["candidates"])
        elapsed = perf_counter() - query_started
        rerank_latencies.append(elapsed)
        indexes = [index for index, score in ranking]
        per_k = {}
        for k in top_k_values:
            per_k[str(k)] = calculate_metrics(row, indexes, k)
            metrics_by_k[k].append(per_k[str(k)])
            counts_by_k[k].append(min(k, len(indexes)))
        query_outputs.append({
            "question_id": row["question_id"],
            "candidate_fingerprint": row["candidate_fingerprint"],
            "rerank_seconds": elapsed,
            "full_ranking": [
                {"candidate_id": row["candidates"][index]["candidate_id"], "score": score}
                for index, score in ranking
            ],
            "metrics_by_top_k": per_k,
        })
        print(f"[rerank] {position}/{len(rows)} seconds={elapsed:.4f}", flush=True)
    write_json(output_dir / "rankings.json", query_outputs)

    aggregates = {}
    metric_counts = {}
    for k in top_k_values:
        aggregates[str(k)], metric_counts[str(k)] = aggregate_metrics(metrics_by_k[k])
    candidate_counts = [len(row["candidates"]) for row in rows]
    summary = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Raw historical queries; Chroma8 + BM25 8; dedup; complete FlashRank ranking.",
        "evaluated_queries": len(rows),
        "full_dataset": len(rows) == validation["dataset_rows"],
        "historical_input_validation": validation,
        "candidate_pool_sha256": sha256_file(candidates_path),
        "reused_candidates": str(args.candidates) if args.candidates else None,
        "configuration": {"retrieval_k_per_source": RETRIEVAL_K,
                          "embedding_model": embedding_model, **configuration},
        "top_k_values": top_k_values,
        "environment": collect_environment(),
        "candidate_count": {"min": min(candidate_counts), "max": max(candidate_counts),
                            "mean": statistics.fmean(candidate_counts), "total": sum(candidate_counts)},
        "quality_metrics_by_top_k": aggregates,
        "quality_metric_query_counts_by_top_k": metric_counts,
        "actual_context_count_by_top_k": {
            str(k): {"min": min(counts_by_k[k]), "max": max(counts_by_k[k]),
                     "mean": statistics.fmean(counts_by_k[k])} for k in top_k_values
        },
        "timing": {
            "total_runtime_seconds": perf_counter() - started,
            "retrieval_phase_including_model_load_seconds": retrieval_phase_seconds,
            "retrieval": latency_summary(retrieval_latencies) if retrieval_latencies else None,
            "reranker_model_load_seconds": load_seconds,
            "reranker_warmup_seconds": warmup_seconds,
            "rerank": latency_summary(rerank_latencies),
        },
        "limitations": [
            "Same dataset and ground truth as before; candidate pools differ from historical runs.",
            "Document relevance is a proxy, not human-labelled chunk relevance.",
            "Evidence coverage uses normalized containment, not semantic equivalence.",
            "nDCG ideal ranking is conditioned on this candidate pool.",
            "Top-k uses one shared complete ranking; rerank latency is not measured separately per k.",
            "No Query Planning, memory, answer generation, token costs, or end-to-end quality measured.",
            "A single sequential run, not a concurrent server load test.",
        ],
    }
    write_json(output_dir / "summary.json", summary)
    print(json.dumps(aggregates, ensure_ascii=False, indent=2), flush=True)
    print(f"Saved new run: {output_dir}", flush=True)


if __name__ == "__main__":
    main()
