"""Hierarchy- and precondition-preserving chunker for technical & equipment manuals."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Dict, List

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_META_LINE_RE = re.compile(
    r"^\s*[-*]?\s*(?:Applies\s*To|Model|Revision|Temp(?:erature)?\s*Range|适用型号|适用版本|工艺条件)\s*[:：]\s*(.+?)\s*$",
    re.IGNORECASE,
)
_CHUNK_TAG_RE = re.compile(r"<!--\s*id:\s*([A-Za-z0-9_.-]+)\s*-->")


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    section_path: str
    text: str
    content_sha256: str
    metadata: Dict[str, str] = field(default_factory=dict)

    @property
    def searchable_text(self) -> str:
        meta_str = " ".join(f"{k}: {v}" for k, v in self.metadata.items())
        return f"{self.section_path}\n{meta_str}\n{self.text}".strip()


def _extract_metadata(lines: List[str]) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    for line in lines:
        m = _META_LINE_RE.match(line)
        if m:
            raw_key = line.split(":", 1)[0].split("：", 1)[0].lstrip("-* ").strip().lower()
            meta[raw_key] = m.group(1).strip()
    return meta


def chunk_markdown_manual(
    markdown_text: str,
    doc_prefix: str = "doc",
    max_chars: int = 1200,
) -> List[DocumentChunk]:
    """Split a Markdown manual by section headings while preserving heading path & preconditions."""
    headings: List[tuple[int, str]] = []
    sections: List[tuple[str, str | None, List[str]]] = []
    current_lines: List[str] = []
    current_explicit_id: str | None = None
    current_path = doc_prefix

    def flush() -> None:
        nonlocal current_lines, current_explicit_id
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_path, current_explicit_id, list(current_lines)))
        current_lines = []
        current_explicit_id = None

    for raw_line in markdown_text.splitlines():
        hm = _HEADING_RE.match(raw_line)
        if hm:
            flush()
            level = len(hm.group(1))
            title_raw = hm.group(2)
            tag_m = _CHUNK_TAG_RE.search(title_raw)
            current_explicit_id = tag_m.group(1) if tag_m else None
            title = _CHUNK_TAG_RE.sub("", title_raw).strip()

            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, title))
            current_path = " > ".join(h[1] for h in headings)
        else:
            tag_m = _CHUNK_TAG_RE.search(raw_line)
            if tag_m and current_explicit_id is None:
                current_explicit_id = tag_m.group(1)
                cleaned = _CHUNK_TAG_RE.sub("", raw_line).strip()
                if cleaned:
                    current_lines.append(cleaned)
            else:
                current_lines.append(raw_line)
    flush()

    chunks: List[DocumentChunk] = []
    seq = 1
    for path, explicit_id, lines in sections:
        meta = _extract_metadata(lines)
        full_body = "\n".join(lines).strip()

        # Split oversized sections cleanly on paragraph boundaries while keeping metadata on every piece
        if len(full_body) <= max_chars:
            pieces = [full_body]
        else:
            pieces = []
            buf: List[str] = []
            cur_len = 0
            for para in full_body.split("\n\n"):
                if buf and cur_len + len(para) + 2 > max_chars:
                    pieces.append("\n\n".join(buf))
                    buf = [para]
                    cur_len = len(para)
                else:
                    buf.append(para)
                    cur_len += len(para) + 2
            if buf:
                pieces.append("\n\n".join(buf))

        for part_idx, piece in enumerate(pieces):
            if explicit_id:
                cid = explicit_id if len(pieces) == 1 else f"{explicit_id}_p{part_idx + 1}"
            else:
                cid = f"{doc_prefix}_{seq:03d}"
            digest = hashlib.sha256(piece.encode("utf-8")).hexdigest()
            chunks.append(
                DocumentChunk(
                    chunk_id=cid,
                    section_path=path,
                    text=piece,
                    content_sha256=digest,
                    metadata=dict(meta),
                )
            )
            seq += 1

    return chunks
