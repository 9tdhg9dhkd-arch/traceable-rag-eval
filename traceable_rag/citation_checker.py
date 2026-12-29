"""Hard citation ID validation and quote-grounding verifier for traceable RAG outputs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set

from .chunker import DocumentChunk
from .retriever import tokenize_technical

_CITE_ID_RE = re.compile(r"\[([A-Za-z][A-Za-z0-9_.-]{1,40})\]")
# Captures inline quote + citation pairs like: "quoted text" [chunk_id] or 「引文」[chunk_id]
_QUOTED_CITE_RE = re.compile(r'(?:["“「]([^"”」]{6,300})["”」])\s*\[([A-Za-z][A-Za-z0-9_.-]{1,40})\]')


@dataclass
class QuoteCheck:
    chunk_id: str
    quote: str
    grounded: bool
    overlap_ratio: float
    reason: str


@dataclass
class CitationCheckResult:
    cited_ids: List[str]
    valid_ids: List[str]
    phantom_ids: List[str]
    out_of_context_ids: List[str]
    quote_checks: List[QuoteCheck] = field(default_factory=list)
    citation_precision: float = 0.0
    quote_faithfulness: float = 0.0
    has_hallucinated_citation: bool = False
    has_ungrounded_quote: bool = False


def extract_cited_ids(answer_text: str) -> List[str]:
    """Extract unique cited chunk IDs in order of appearance."""
    return list(dict.fromkeys(_CITE_ID_RE.findall(answer_text)))


def _quote_overlap(quote: str, chunk_text: str) -> float:
    norm_q = re.sub(r"\s+", " ", quote).strip().lower()
    norm_c = re.sub(r"\s+", " ", chunk_text).strip().lower()
    if norm_q and norm_q in norm_c:
        return 1.0
    q_toks = tokenize_technical(quote)
    c_toks = set(tokenize_technical(chunk_text))
    if not q_toks:
        return 0.0
    hits = sum(1 for t in q_toks if t in c_toks)
    return hits / len(q_toks)


def verify_citations(
    answer_text: str,
    corpus_by_id: Dict[str, DocumentChunk],
    retrieved_ids: Optional[Iterable[str]] = None,
    quote_threshold: float = 0.80,
) -> CitationCheckResult:
    """Verify that every cited chunk ID exists, was retrieved, and actually supports its quote."""
    cited = extract_cited_ids(answer_text)
    ret_set: Optional[Set[str]] = set(retrieved_ids) if retrieved_ids is not None else None

    valid_ids: List[str] = []
    phantom_ids: List[str] = []
    out_of_context_ids: List[str] = []

    for cid in cited:
        if cid not in corpus_by_id:
            phantom_ids.append(cid)
        elif ret_set is not None and cid not in ret_set:
            out_of_context_ids.append(cid)
        else:
            valid_ids.append(cid)

    quote_checks: List[QuoteCheck] = []
    for quote, cid in _QUOTED_CITE_RE.findall(answer_text):
        if cid not in corpus_by_id:
            quote_checks.append(QuoteCheck(cid, quote, False, 0.0, "phantom_chunk_id"))
            continue
        if ret_set is not None and cid not in ret_set:
            quote_checks.append(QuoteCheck(cid, quote, False, 0.0, "chunk_not_in_retrieved_context"))
            continue
        overlap = _quote_overlap(quote, corpus_by_id[cid].searchable_text)
        grounded = overlap >= quote_threshold
        quote_checks.append(
            QuoteCheck(cid, quote, grounded, round(overlap, 4), "ok" if grounded else "low_token_overlap")
        )

    cite_prec = (len(valid_ids) / len(cited)) if cited else 0.0
    quote_faith = (
        sum(1 for qc in quote_checks if qc.grounded) / len(quote_checks)
        if quote_checks
        else (1.0 if (cited and not phantom_ids and not out_of_context_ids) else 0.0)
    )

    return CitationCheckResult(
        cited_ids=cited,
        valid_ids=valid_ids,
        phantom_ids=phantom_ids,
        out_of_context_ids=out_of_context_ids,
        quote_checks=quote_checks,
        citation_precision=cite_prec,
        quote_faithfulness=quote_faith,
        has_hallucinated_citation=bool(phantom_ids or out_of_context_ids),
        has_ungrounded_quote=any(not qc.grounded for qc in quote_checks),
    )
