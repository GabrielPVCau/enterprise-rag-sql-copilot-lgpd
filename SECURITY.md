# Security Policy

## Reporting a Vulnerability

If you discover a security issue — such as a PII masking bypass, SQL read-only escape, RBAC policy bypass, or prompt-injection gap — please **do not** open a public GitHub issue with exploit details.

Instead, report it privately via one of the following channels:
- **GitHub Private Vulnerability Reporting** (Security tab -> *Report a vulnerability*, when enabled)
- **Direct contact** to the maintainer via [GitHub (@GabrielPVCau)](https://github.com/GabrielPVCau) or [LinkedIn](https://www.linkedin.com/in/gabrielcau/)

Please include:
1. A clear description of the vulnerability and the affected component (e.g., `app/guardrails.py`, `app/sql_agent.py`, `app/rbac.py`).
2. Minimal reproduction steps or input payload (without real personal or customer data).
3. Potential impact and suggested remediation, if known.

We aim to acknowledge reports within **3 business days** and coordinate a fix before public disclosure.

---

## LGPD & PII Security Posture

This repository implements a deterministic edge-guardrail architecture (documented in [docs/ADR-001-lgpd-guardrails.md](./docs/ADR-001-lgpd-guardrails.md)):

- **Pre-LLM Edge Masking (`app/guardrails.py`):** Structured PII patterns (`CPF`, `CNPJ`, `EMAIL`, `TELEFONE`, `CARTAO`) are masked via `mask_pii()` before prompt processing, RAG indexing, or external LLM routing.
- **Prompt Injection & DDL/DML Blocking (`detect_prompt_injection`):** Known jailbreak phrases, system-prompt extraction attempts, and destructive SQL keywords (`DROP TABLE`, `DELETE FROM`, `TRUNCATE TABLE`, `ALTER TABLE`) are blocked at the boundary.
- **Least-Privilege RBAC (`app/rbac.py`):** Access to SQLite tables (`allowed_tables`) and document tags (`allowed_doc_tags`) is strictly scoped per role (`analyst`, `manager`, `executive`).
- **Read-Only SQL & Cell Masking (`app/sql_agent.py`):** `_validate_sql()` enforces `SELECT`-only queries, blocks DDL/DML/pragma keywords (`FORBIDDEN_SQL`), verifies referenced tables against `policy.allowed_tables`, and runs `mask_pii()` on every returned string cell.
- **Post-Generation Zero-Leakage Verification (`app/evals.py`):** Every response is checked with `verify_zero_pii_leakage()` and logged with metadata (without storing raw unmasked user prompts) in `data/audit_trail.jsonl`.

### Known Scope & Production Hardening Notes
- **Demo Dataset:** `data/init_db.py` and `data/sample_contracts/` contain synthetic B2B demo data only. Never commit real `.db`, `.jsonl`, or `.env` files (excluded via `.gitignore`).
- **Unstructured Proper Names:** Current regex guardrails target structured identifiers (`CPF`, `CNPJ`, email, phone, card). Production deployments handling free-form personal names should layer an on-premise NER model (e.g., Microsoft Presidio / spaCy) before external LLM calls.
