# Contributing

Thank you for your interest in improving **Enterprise RAG + SQL Copilot (LGPD Guardrails, RBAC & FinOps Evals)**.

## Local Development Setup

### Prerequisites
- **Python 3.11+** (tested in CI on Python 3.11)
- `git` (and optionally Docker / Docker Compose)

### 1. Clone and Install Dependencies
```bash
git clone https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd.git
cd enterprise-rag-sql-copilot-lgpd
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .venv\Scripts\Activate.ps1

pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Run the Application Locally
The app runs 100% locally with synthetic data and requires no external API keys:
```bash
uvicorn app.main:app --reload --port 8000
```
- Dashboard: `http://localhost:8000`
- OpenAPI / Swagger docs: `http://localhost:8000/docs`

Or run via Docker Compose:
```bash
docker compose up --build
```

### 3. Run the Test Suite (`pytest`)
Matches the GitHub Actions CI check (`.github/workflows/ci.yml`):
```bash
python -m pytest -v
```

---

## Engineering & Security Expectations

Any change touching queries, guardrails, RAG, or SQL execution must preserve the core invariants:
1. **Zero PII Leakage:** No raw `CPF`, `CNPJ`, `EMAIL`, `TELEFONE`, or `CARTAO` values may pass `mask_pii()` or appear in API responses (`verify_zero_pii_leakage()`).
2. **Least-Privilege RBAC:** Respect `RolePolicy.allowed_tables` and `RolePolicy.allowed_doc_tags` defined in `app/rbac.py`.
3. **Strict Read-Only SQL:** Never weaken `_validate_sql()` or `FORBIDDEN_SQL` in `app/sql_agent.py`.
4. **No Sensitive Artifacts:** Do not commit `.env`, `data/*.db`, or `data/*.jsonl`.

---

## Pull Request Guidelines

1. Fork or create a focused branch (e.g., `feat/...`, `fix/...`, `docs/...`).
2. Keep PRs small, scoped, and well-tested — add or update tests in `tests/` when changing behavior.
3. Ensure `python -m pytest -v` passes with zero failures before opening your PR.
4. Write a clear PR description explaining **what** changed, **why**, and **how** it was verified.
