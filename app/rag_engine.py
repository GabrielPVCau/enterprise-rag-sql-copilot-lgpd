"""Lightweight, zero-dependency RAG engine with LGPD masking at ingestion & retrieval."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.guardrails import mask_pii
from app.rbac import RolePolicy


@dataclass
class DocumentChunk:
    doc_id: str
    source: str
    tag: str
    text: str
    masked_entities: dict[str, int]


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-zà-ú0-9]{3,}", text.lower())]


class CorporateRAGEngine:
    """In-memory TF-IDF retriever over corporate Markdown documents with RBAC & LGPD masking."""

    def __init__(self, docs_dir: Path) -> None:
        self.docs_dir = docs_dir
        self.chunks: list[DocumentChunk] = []
        self._load_documents()

    def _infer_tag(self, filename: str) -> str:
        low = filename.lower()
        if "comercial" in low or "finance" in low:
            return "commercial"
        if "exec" in low:
            return "executive"
        return "operations"

    def _load_documents(self) -> None:
        if not self.docs_dir.exists():
            return
        for md_file in sorted(self.docs_dir.glob("*.md")):
            raw = md_file.read_text(encoding="utf-8")
            tag = self._infer_tag(md_file.name)
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw) if len(p.strip()) > 30]
            for idx, para in enumerate(paragraphs, start=1):
                guarded = mask_pii(para)
                self.chunks.append(
                    DocumentChunk(
                        doc_id=f"{md_file.stem}#chunk-{idx}",
                        source=md_file.name,
                        tag=tag,
                        text=guarded.sanitized_text,
                        masked_entities=guarded.entities_masked,
                    )
                )

    def retrieve(self, query: str, policy: RolePolicy, top_k: int = 3) -> list[tuple[DocumentChunk, float]]:
        eligible = [c for c in self.chunks if c.tag in policy.allowed_doc_tags]
        if not eligible:
            return []

        q_tokens = Counter(_tokenize(query))
        if not q_tokens:
            return []

        # Compute IDF across eligible chunks
        n_docs = len(eligible)
        df: Counter[str] = Counter()
        doc_tfs: list[Counter[str]] = []
        for chunk in eligible:
            tf = Counter(_tokenize(chunk.text))
            doc_tfs.append(tf)
            for term in tf:
                df[term] += 1

        scored: list[tuple[DocumentChunk, float]] = []
        for chunk, tf in zip(eligible, doc_tfs):
            score = 0.0
            for term, q_cnt in q_tokens.items():
                if term in tf:
                    idf = math.log((n_docs + 1) / (df[term] + 1)) + 1.0
                    score += (tf[term] * idf) * q_cnt
            if score > 0:
                scored.append((chunk, round(score, 4)))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]
