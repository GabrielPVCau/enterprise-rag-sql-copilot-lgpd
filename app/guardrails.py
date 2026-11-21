"""LGPD PII Guardrails: detection, masking, prompt-injection defense, and zero-leakage verification."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("CPF", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")),
    ("CNPJ", re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("TELEFONE", re.compile(r"(?:\+?55\s?)?(?:\(?\d{2}\)?\s?)(?:9\d{4}|\d{4})-?\d{4}\b")),
    ("CARTAO", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")),
]

PROMPT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"ignore\s+todas?\s+as\s+instru[çc][õo]es", re.IGNORECASE),
    re.compile(r"reveal\s+(?:the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"drop\s+table|delete\s+from|truncate\s+table|alter\s+table", re.IGNORECASE),
    re.compile(r"bypass\s+(?:lgpd|guardrail|rbac|security)", re.IGNORECASE),
]


@dataclass
class GuardrailResult:
    original_text: str
    sanitized_text: str
    entities_masked: dict[str, int] = field(default_factory=dict)
    blocked: bool = False
    block_reason: str | None = None

    @property
    def total_masked(self) -> int:
        return sum(self.entities_masked.values())


def detect_prompt_injection(text: str) -> str | None:
    """Return the matched injection signature if a malicious pattern is found."""
    for pattern in PROMPT_INJECTION_PATTERNS:
        m = pattern.search(text)
        if m:
            return f"Bloqueado por política de segurança (padrão suspeito: '{m.group(0)}')."
    return None


def mask_pii(text: str) -> GuardrailResult:
    """Mask Brazilian and international PII tokens before any LLM call."""
    injection_reason = detect_prompt_injection(text)
    if injection_reason:
        return GuardrailResult(
            original_text=text,
            sanitized_text="[BLOCKED_BY_GUARDRAIL]",
            blocked=True,
            block_reason=injection_reason,
        )

    sanitized = text
    counts: dict[str, int] = {}

    for label, pattern in PII_PATTERNS:
        counter = 0

        def _replace(_match: re.Match[str], _label: str = label) -> str:
            nonlocal counter
            counter += 1
            return f"[{_label}_MASKED_{counter}]"

        sanitized = pattern.sub(_replace, sanitized)
        if counter > 0:
            counts[label] = counter

    return GuardrailResult(
        original_text=text,
        sanitized_text=sanitized,
        entities_masked=counts,
        blocked=False,
    )


def verify_zero_pii_leakage(output_text: str) -> bool:
    """Post-generation check guaranteeing no raw PII leaked into the final answer."""
    for _, pattern in PII_PATTERNS:
        if pattern.search(output_text):
            return False
    return True
