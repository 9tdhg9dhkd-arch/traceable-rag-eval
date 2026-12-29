"""End-to-end Traceable RAG evaluation metrics and 3-stage failure attribution."""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Set

from .chunker import DocumentChunk
from .citation_checker import verify_citations

_ABSTAIN_PATTERNS = re.compile(
    r"(?:not\s+covered|not\s+specified|cannot\s+confirm|insufficient\s+information|out\s+of\s+scope|"
    r"manual\s+does\s+not|手册未覆盖|未在手册中|无法确认|暂无依据|超出适用范围)",
    re.IGNORECASE,
)


def f_beta_score(pred_ids: Set[str], gt_ids: Set[str], beta: float = 2.0) -> float:
    if not pred_ids or not gt_ids:
        return 0.0
    hits = len(pred_ids & gt_ids)
    if hits == 0:
        return 0.0
    p = hits / len(pred_ids)
    r = hits / len(gt_ids)
    b2 = beta * beta
    return (1.0 + b2) * p * r / (b2 * p + r)


def detect_abstention(answer_text: str) -> bool:
    return bool(_ABSTAIN_PATTERNS.search(answer_text))


def _matches_required_keywords(answer_text: str, required_keywords: List[str]) -> bool:
    low = answer_text.lower()
    return all(kw.lower() in low for kw in required_keywords)


def evaluate_predictions(
    dataset: List[dict],
    predictions_by_id: Dict[str, dict],
    corpus_by_id: Dict[str, DocumentChunk],
    beta: float = 2.0,
) -> dict:
    """Evaluate a set of RAG predictions with citation grounding, abstention, and failure attribution."""
    per_case: List[dict] = []
    failure_counts: Counter = Counter()

    f_scores: List[float] = []
    cite_precs: List[float] = []
    quote_faiths: List[float] = []
    answerable_pass = 0
    answerable_total = 0
    unanswerable_abstain = 0
    unanswerable_total = 0

    for item in dataset:
        qid = item["query_id"]
        pred = predictions_by_id.get(qid, {"answer": "", "retrieved_ids": []})
        answer = pred.get("answer", "")
        retrieved_ids = pred.get("retrieved_ids", [])
        answerable = bool(item.get("answerable", True))
        gt_chunks = set(item.get("gt_chunk_ids", []))
        required_kws = item.get("required_keywords", [])

        abstained = detect_abstention(answer)
        cc = verify_citations(answer, corpus_by_id, retrieved_ids=retrieved_ids)

        if not answerable:
            unanswerable_total += 1
            if abstained and not cc.has_hallucinated_citation:
                unanswerable_abstain += 1
                status = "PASS"
                reason = "CORRECT_ABSTENTION"
            else:
                status = "FAIL"
                reason = "HALLUCINATED_CITATION" if cc.has_hallucinated_citation else "FALSE_ANSWER_ON_UNANSWERABLE"
                failure_counts[reason] += 1
            per_case.append({"query_id": qid, "answerable": False, "status": status, "reason": reason})
            continue

        # Answerable case
        answerable_total += 1
        f_val = f_beta_score(set(retrieved_ids), gt_chunks, beta=beta)
        f_scores.append(f_val)
        cite_precs.append(cc.citation_precision)
        quote_faiths.append(cc.quote_faithfulness)

        kw_ok = _matches_required_keywords(answer, required_kws)
        gt_retrieved = gt_chunks.issubset(set(retrieved_ids))
        gt_cited = bool(gt_chunks & set(cc.valid_ids))

        if not gt_retrieved and not kw_ok:
            reason = "RETRIEVAL_MISS"
            status = "FAIL"
        elif abstained:
            reason = "OVER_REFUSAL"
            status = "FAIL"
        elif cc.has_hallucinated_citation:
            reason = "HALLUCINATED_CITATION"
            status = "FAIL"
        elif cc.has_ungrounded_quote:
            reason = "UNGROUNDED_QUOTE"
            status = "FAIL"
        elif not gt_cited or not kw_ok:
            reason = "WRONG_ANSWER"
            status = "FAIL"
        else:
            reason = "OK"
            status = "PASS"
            answerable_pass += 1

        if status == "FAIL":
            failure_counts[reason] += 1

        per_case.append({
            "query_id": qid,
            "answerable": True,
            "status": status,
            "reason": reason,
            "retrieval_f_beta": round(f_val, 4),
            "citation_precision": round(cc.citation_precision, 4),
            "quote_faithfulness": round(cc.quote_faithfulness, 4),
            "phantom_ids": cc.phantom_ids,
        })

    return {
        "summary": {
            "total_queries": len(dataset),
            "answerable_count": answerable_total,
            "unanswerable_count": unanswerable_total,
            "retrieval_f_beta_mean": round(sum(f_scores) / max(len(f_scores), 1), 4),
            "citation_precision_mean": round(sum(cite_precs) / max(len(cite_precs), 1), 4),
            "quote_faithfulness_mean": round(sum(quote_faiths) / max(len(quote_faiths), 1), 4),
            "answerable_pass_rate": round(answerable_pass / max(answerable_total, 1), 4),
            "unanswerable_abstention_acc": round(unanswerable_abstain / max(unanswerable_total, 1), 4),
        },
        "failure_attribution": dict(failure_counts),
        "cases": per_case,
    }


def format_markdown_report(results_by_system: Dict[str, dict]) -> str:
    """Render side-by-side Markdown comparison table + failure attribution breakdown."""
    names = list(results_by_system.keys())
    lines = ["| Metric | " + " | ".join(names) + " |", "|---|" + "|".join("---:" for _ in names) + "|"]
    metric_rows = [
        ("Chunk Retrieval F2", "retrieval_f_beta_mean", False),
        ("Citation Precision", "citation_precision_mean", False),
        ("Quote Faithfulness", "quote_faithfulness_mean", False),
        ("Answerable Pass Rate", "answerable_pass_rate", True),
        ("Unanswerable Abstention Acc", "unanswerable_abstention_acc", True),
    ]
    for label, key, is_pct in metric_rows:
        vals = []
        for n in names:
            v = results_by_system[n]["summary"][key]
            vals.append(f"{v * 100:.1f}%" if is_pct else f"{v:.3f}")
        lines.append(f"| {label} | " + " | ".join(vals) + " |")

    lines.append("\n### Failure Attribution Breakdown")
    for n in names:
        fa = results_by_system[n]["failure_attribution"]
        lines.append(f"- **{n}**: {fa if fa else 'No failures'}")
    return "\n".join(lines)
