"""Technical-code- and CJK-aware pure-Python Okapi BM25 retriever with metadata pre-filtering."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Optional, Tuple

from .chunker import DocumentChunk

# Keeps hyphenated/underscored engineering codes intact (e.g. E-402, CHM-300, VDD_3V3)
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-_./][A-Za-z0-9]+)*|[\u4e00-\u9fff]")


def tokenize_technical(text: str) -> List[str]:
    """Tokenize engineering text preserving compound alarm/model codes and CJK characters."""
    return [t.lower() for t in _TOKEN_RE.findall(text)]


class BM25Retriever:
    """Zero-dependency Okapi BM25 retriever over DocumentChunk objects."""

    def __init__(self, chunks: List[DocumentChunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._doc_tokens: List[List[str]] = [tokenize_technical(c.searchable_text) for c in chunks]
        self._doc_freqs: List[Counter] = [Counter(toks) for toks in self._doc_tokens]
        self._doc_lens: List[int] = [len(toks) for toks in self._doc_tokens]
        self._avgdl: float = sum(self._doc_lens) / max(len(self._doc_lens), 1)

        df: Counter = Counter()
        for counts in self._doc_freqs:
            for tok in counts:
                df[tok] += 1
        n = max(len(chunks), 1)
        self._idf: Dict[str, float] = {
            tok: math.log((n - freq + 0.5) / (freq + 0.5) + 1.0)
            for tok, freq in df.items()
        }

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        required_metadata: Optional[Dict[str, str]] = None,
    ) -> List[Tuple[DocumentChunk, float]]:
        q_tokens = tokenize_technical(query)
        scored: List[Tuple[DocumentChunk, float]] = []

        for idx, chunk in enumerate(self.chunks):
            if required_metadata:
                mismatch = False
                for k, v in required_metadata.items():
                    c_val = chunk.metadata.get(k.lower(), "")
                    if c_val and v.lower() not in c_val.lower() and "all" not in c_val.lower():
                        mismatch = True
                        break
                if mismatch:
                    continue

            tf = self._doc_freqs[idx]
            dl = self._doc_lens[idx]
            score = 0.0
            for tok in q_tokens:
                if tok not in tf:
                    continue
                f = tf[tok]
                idf = self._idf.get(tok, 0.0)
                score += idf * (f * (self.k1 + 1.0)) / (f + self.k1 * (1.0 - self.b + self.b * dl / max(self._avgdl, 1.0)))
            scored.append((chunk, score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]
