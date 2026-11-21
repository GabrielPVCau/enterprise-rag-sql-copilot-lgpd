"""Least-Privilege RBAC policies for SQL tables and corporate document scopes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RolePolicy:
    role: str
    allowed_tables: frozenset[str]
    allowed_doc_tags: frozenset[str]
    can_view_financial_totals: bool


POLICIES: dict[str, RolePolicy] = {
    "analyst": RolePolicy(
        role="analyst",
        allowed_tables=frozenset({"contratos", "sla_entregas"}),
        allowed_doc_tags=frozenset({"public", "operations"}),
        can_view_financial_totals=False,
    ),
    "manager": RolePolicy(
        role="manager",
        allowed_tables=frozenset({"contratos", "sla_entregas", "faturas"}),
        allowed_doc_tags=frozenset({"public", "operations", "commercial"}),
        can_view_financial_totals=True,
    ),
    "executive": RolePolicy(
        role="executive",
        allowed_tables=frozenset({"contratos", "sla_entregas", "faturas", "clientes"}),
        allowed_doc_tags=frozenset({"public", "operations", "commercial", "executive"}),
        can_view_financial_totals=True,
    ),
}


def get_policy(role: str) -> RolePolicy:
    normalized = (role or "analyst").strip().lower()
    if normalized not in POLICIES:
        raise ValueError(f"Role inválida: '{role}'. Use uma de: {', '.join(POLICIES)}.")
    return POLICIES[normalized]
