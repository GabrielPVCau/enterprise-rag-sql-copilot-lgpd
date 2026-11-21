"""Read-only NL-to-SQL engine with strict RBAC table allowlist and LGPD result masking."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.guardrails import mask_pii
from app.rbac import RolePolicy


FORBIDDEN_SQL = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|ATTACH|PRAGMA|CREATE|REPLACE)\b",
    re.IGNORECASE,
)


@dataclass
class SQLQueryResult:
    executed: bool
    sql: str | None
    rows: list[dict]
    denied_reason: str | None = None


def _validate_sql(sql: str, policy: RolePolicy) -> str | None:
    """Enforce read-only SELECT and RBAC table allowlist."""
    if not sql.strip().lower().startswith("select"):
        return "Apenas consultas SELECT (read-only) são permitidas."
    if FORBIDDEN_SQL.search(sql):
        return "Comando SQL bloqueado por política read-only."

    referenced_tables = set(re.findall(r"\b(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql, re.IGNORECASE))
    unauthorized = {t.lower() for t in referenced_tables} - set(policy.allowed_tables)
    if unauthorized:
        return (
            f"Acesso negado por RBAC (role='{policy.role}'): tabela(s) não autorizada(s): "
            f"{', '.join(sorted(unauthorized))}."
        )
    return None


def translate_question_to_sql(question: str) -> str | None:
    """Deterministic NL-to-SQL router for common enterprise analytics questions."""
    q = question.lower()
    if any(k in q for k in ("fatura", "receita", "faturamento", "valor", "financeiro", "pagamento")):
        return (
            "SELECT c.setor, COUNT(f.id) AS total_faturas, ROUND(SUM(f.valor_brl), 2) AS receita_total_brl "
            "FROM faturas f JOIN contratos c ON c.id = f.contrato_id "
            "GROUP BY c.setor ORDER BY receita_total_brl DESC LIMIT 10"
        )
    if any(k in q for k in ("sla", "atraso", "entrega", "estabilidade", "incidente")):
        return (
            "SELECT setor, ROUND(AVG(sla_pct), 2) AS sla_medio_pct, SUM(incidentes) AS total_incidentes "
            "FROM sla_entregas GROUP BY setor ORDER BY sla_medio_pct DESC LIMIT 10"
        )
    if any(k in q for k in ("cliente", "contato", "cpf", "cnpj", "email")):
        return "SELECT id, razao_social, setor, contato_email, documento FROM clientes LIMIT 10"
    if any(k in q for k in ("contrato", "ativo", "vigente", "renovacao", "renovação")):
        return (
            "SELECT codigo, setor, status, prazo_meses FROM contratos "
            "ORDER BY prazo_meses DESC LIMIT 10"
        )
    return None


def run_safe_sql(db_path: Path, question: str, policy: RolePolicy) -> SQLQueryResult:
    sql = translate_question_to_sql(question)
    if not sql:
        return SQLQueryResult(executed=False, sql=None, rows=[])

    error = _validate_sql(sql, policy)
    if error:
        return SQLQueryResult(executed=False, sql=sql, rows=[], denied_reason=error)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(sql)
        raw_rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    # Mask any PII present inside SQL result cells before returning to LLM/UI
    masked_rows: list[dict] = []
    for row in raw_rows:
        clean_row = {}
        for k, v in row.items():
            if isinstance(v, str):
                clean_row[k] = mask_pii(v).sanitized_text
            else:
                clean_row[k] = v
        masked_rows.append(clean_row)

    return SQLQueryResult(executed=True, sql=sql, rows=masked_rows)
