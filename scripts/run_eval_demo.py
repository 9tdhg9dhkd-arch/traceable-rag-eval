"""End-to-end demo: chunk industrial manual, test BM25 retrieval, and compare Baseline vs Traceable RAG."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from traceable_rag.chunker import chunk_markdown_manual
from traceable_rag.metrics import evaluate_predictions, format_markdown_report
from traceable_rag.retriever import BM25Retriever


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    manual_text = (ROOT / "examples" / "sample_manual.md").read_text(encoding="utf-8")
    chunks = chunk_markdown_manual(manual_text, doc_prefix="manual")
    corpus_by_id = {c.chunk_id: c for c in chunks}
    print(f"Indexed {len(chunks)} chunks with metadata:")
    for c in chunks:
        print(f"  - [{c.chunk_id}] {c.section_path} | meta={c.metadata}")

    dataset = load_jsonl(ROOT / "examples" / "eval_dataset.jsonl")

    # Quick BM25 top-1 sanity check on answerable queries
    retriever = BM25Retriever(chunks)
    bm25_top1 = 0
    ans_count = 0
    for item in dataset:
        if item["answerable"]:
            ans_count += 1
            hits = retriever.retrieve(item["query"], top_k=1)
            if hits and hits[0][0].chunk_id in item["gt_chunk_ids"]:
                bm25_top1 += 1
    print(f"\nBM25 Top-1 Recall on answerable queries: {bm25_top1}/{ans_count} ({100.0 * bm25_top1 / ans_count:.1f}%)")

    # Evaluate Baseline RAG vs Traceable RAG predictions
    raw_preds = load_jsonl(ROOT / "examples" / "sample_predictions.jsonl")
    by_sys: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in raw_preds:
        by_sys[row["system"]][row["query_id"]] = row

    results = {
        sys_name: evaluate_predictions(dataset, preds, corpus_by_id, beta=2.0)
        for sys_name, preds in by_sys.items()
    }

    print("\n=== Evaluation Report ===\n")
    print(format_markdown_report(results))


if __name__ == "__main__":
    main()
