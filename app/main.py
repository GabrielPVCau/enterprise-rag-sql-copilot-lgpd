"""FastAPI entrypoint for Enterprise RAG + SQL Copilot with LGPD Guardrails & Evals."""

from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.evals import evaluate_and_log, read_recent_audits
from app.guardrails import mask_pii
from app.rag_engine import CorporateRAGEngine
from app.rbac import get_policy
from app.sql_agent import run_safe_sql
from data.init_db import init_database


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "sample_contracts"
DB_PATH = DATA_DIR / "enterprise_demo.db"
AUDIT_LOG_PATH = DATA_DIR / "audit_trail.jsonl"
STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"

init_database(DB_PATH)
rag_engine = CorporateRAGEngine(DOCS_DIR)

app = FastAPI(
    title="Enterprise RAG + SQL Copilot (LGPD Guardrails & Evals)",
    version="1.0.0",
    description="Reference architecture for governed enterprise GenAI combining RAG, read-only SQL, RBAC, LGPD PII masking, and FinOps Evals.",
)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    role: str = Field(default="analyst", description="RBAC role: analyst | manager | executive")


def _synthesize_answer(sanitized_question: str, rag_hits: list, sql_res) -> str:
    parts: list[str] = []
    if sql_res.denied_reason:
        parts.append(f"[RBAC SQL] {sql_res.denied_reason}")
    elif sql_res.executed and sql_res.rows:
        preview = "; ".join(
            ", ".join(f"{k}={v}" for k, v in row.items()) for row in sql_res.rows[:4]
        )
        parts.append(f"[SQL Read-Only] Resultados encontrados ({len(sql_res.rows)} linha(s)): {preview}.")

    if rag_hits:
        top_chunk, score = rag_hits[0]
        parts.append(
            f"[RAG Documental | {top_chunk.source} | score={score}] {top_chunk.text[:360]}"
        )

    if not parts:
        parts.append(
            f"Nenhuma evidência autorizada encontrada para '{sanitized_question}' dentro do escopo RBAC atual."
        )
    return "\n\n".join(parts)


@app.get("/", response_class=HTMLResponse)
def serve_dashboard() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "rag_chunks_indexed": len(rag_engine.chunks),
        "database_ready": DB_PATH.is_file(),
    }


@app.post("/api/query")
def query_copilot(req: QueryRequest) -> dict:
    t0 = time.perf_counter()
    try:
        policy = get_policy(req.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    guardrail = mask_pii(req.question)
    if guardrail.blocked:
        latency_ms = (time.perf_counter() - t0) * 1000
        answer = guardrail.block_reason or "Requisição bloqueada por política de segurança."
        evals = evaluate_and_log(
            audit_log_path=AUDIT_LOG_PATH,
            role=policy.role,
            prompt_text=guardrail.sanitized_text,
            answer_text=answer,
            latency_ms=latency_ms,
            pii_masked_count=0,
            grounded_sources_count=0,
            blocked=True,
        )
        return {
            "blocked": True,
            "role": policy.role,
            "sanitized_question": guardrail.sanitized_text,
            "entities_masked": {},
            "answer": answer,
            "sql": None,
            "sql_rows": [],
            "rag_sources": [],
            "evals": asdict(evals),
        }

    rag_hits = rag_engine.retrieve(guardrail.sanitized_text, policy=policy, top_k=3)
    sql_res = run_safe_sql(DB_PATH, guardrail.sanitized_text, policy=policy)
    answer = _synthesize_answer(guardrail.sanitized_text, rag_hits, sql_res)
    latency_ms = (time.perf_counter() - t0) * 1000

    grounded_count = len(rag_hits) + (1 if sql_res.executed and sql_res.rows else 0)
    evals = evaluate_and_log(
        audit_log_path=AUDIT_LOG_PATH,
        role=policy.role,
        prompt_text=guardrail.sanitized_text,
        answer_text=answer,
        latency_ms=latency_ms,
        pii_masked_count=guardrail.total_masked,
        grounded_sources_count=grounded_count,
        blocked=False,
    )

    return {
        "blocked": False,
        "role": policy.role,
        "sanitized_question": guardrail.sanitized_text,
        "entities_masked": guardrail.entities_masked,
        "answer": answer,
        "sql": sql_res.sql,
        "sql_denied_reason": sql_res.denied_reason,
        "sql_rows": sql_res.rows,
        "rag_sources": [
            {"doc_id": c.doc_id, "source": c.source, "tag": c.tag, "score": s}
            for c, s in rag_hits
        ],
        "evals": asdict(evals),
    }


@app.get("/api/audit")
def get_audit_trail(limit: int = 20) -> dict:
    return {"items": read_recent_audits(AUDIT_LOG_PATH, limit=min(max(limit, 1), 100))}
