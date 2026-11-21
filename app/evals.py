"""Automated Evals (groundedness, PII leakage, latency, FinOps token cost) & JSONL audit log."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.guardrails import verify_zero_pii_leakage


# Reference FinOps pricing (USD per 1M tokens — conservative enterprise blend)
INPUT_COST_PER_1M = 0.30
OUTPUT_COST_PER_1M = 1.20


@dataclass
class EvalMetrics:
    timestamp_utc: str
    role: str
    latency_ms: float
    input_tokens_est: int
    output_tokens_est: int
    estimated_cost_usd: float
    pii_masked_count: int
    zero_pii_leakage: bool
    grounded_sources_count: int
    groundedness_score: float
    blocked: bool


def evaluate_and_log(
    *,
    audit_log_path: Path,
    role: str,
    prompt_text: str,
    answer_text: str,
    latency_ms: float,
    pii_masked_count: int,
    grounded_sources_count: int,
    blocked: bool,
) -> EvalMetrics:
    in_tokens = max(1, int(len(prompt_text.split()) * 1.35))
    out_tokens = max(1, int(len(answer_text.split()) * 1.35))
    cost_usd = round(
        (in_tokens / 1_000_000) * INPUT_COST_PER_1M + (out_tokens / 1_000_000) * OUTPUT_COST_PER_1M,
        6,
    )
    zero_leak = verify_zero_pii_leakage(answer_text)
    groundedness = 1.0 if blocked else (1.0 if grounded_sources_count >= 1 else 0.35)

    metrics = EvalMetrics(
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        role=role,
        latency_ms=round(latency_ms, 2),
        input_tokens_est=in_tokens,
        output_tokens_est=out_tokens,
        estimated_cost_usd=cost_usd,
        pii_masked_count=pii_masked_count,
        zero_pii_leakage=zero_leak,
        grounded_sources_count=grounded_sources_count,
        groundedness_score=groundedness,
        blocked=blocked,
    )

    audit_log_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(metrics), ensure_ascii=False) + "\n")

    return metrics


def read_recent_audits(audit_log_path: Path, limit: int = 20) -> list[dict]:
    if not audit_log_path.is_file():
        return []
    lines = audit_log_path.read_text(encoding="utf-8").splitlines()
    out: list[dict] = []
    for ln in lines[-limit:]:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return list(reversed(out))
