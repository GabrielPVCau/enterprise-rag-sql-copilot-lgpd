[🇺🇸 English](README.md) · [🇧🇷 Português](README.pt-BR.md)

# Enterprise RAG + SQL Copilot — LGPD Guardrails, RBAC & FinOps Evals

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![CI](https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd/actions/workflows/ci.yml/badge.svg)](https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd/actions/workflows/ci.yml)
[![LGPD Compliant](https://img.shields.io/badge/LGPD-Zero%20PII%20Leakage-22c55e)](#lgpd-privacy--security-guardrails)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate)](./LICENSE)

> **Reference Architecture for Governed Enterprise Generative AI:** combines **corporate document RAG**, **read-only SQL querying**, **edge LGPD PII masking before any LLM call**, **least-privilege RBAC access control**, and **real-time Evals + FinOps telemetry** with an append-only audit trail.

---

## Why Does This Project Exist?

In production **Software Engineering & Enterprise Generative AI** initiatives, the main blocker to shipping LLM-powered systems in mid-to-large organizations is rarely prompt quality — it is **4 enterprise risks**:

1. **Sensitive Data Leakage (LGPD / GDPR):** accidental exposure of Brazilian tax IDs (`CPF`, `CNPJ`), emails, phone numbers, or payment card numbers to external LLM APIs.
2. **Unauthorized Access to Structured Data:** an operations analyst querying financial tables or triggering `DROP`/`DELETE` statements through an NL-to-SQL agent.
3. **Hallucinations & Lack of Auditability:** ungrounded answers without verifiable sources and no audit log of who queried what.
4. **Unpredictable Cost (FinOps):** zero visibility into per-query latency and estimated token spend before scaling to production.

This repository provides a runnable, test-covered reference implementation addressing all four risks with a lean, deterministic architecture ready to evolve on **AWS, Azure, or GCP**.

---

## Reference Architecture

```mermaid
flowchart LR
    U["User / Stakeholder<br/>(Role: analyst | manager | executive)"] --> UI["Web Dashboard / FastAPI API<br/>POST /api/query"]
    UI --> G1["1. LGPD & Security Guardrails<br/>PII Masking + Prompt Injection Blocker"]
    G1 -- "Blocked" --> AUD["Audit Trail<br/>JSONL + Evals"]
    G1 -- "Sanitized Prompt" --> RBAC["2. RBAC Engine<br/>Least-Privilege Policy"]
    RBAC --> RAG["3a. Document RAG<br/>Masked Chunks + Tag Scope"]
    RBAC --> SQL["3b. Read-Only NL-to-SQL<br/>SELECT Allowlist + Cell Masking"]
    RAG --> SYN["4. Grounded Synthesis<br/>(Local or LLM via OpenRouter/AWS Bedrock)"]
    SQL --> SYN
    SYN --> G2["5. Post-Check & FinOps Evals<br/>Zero PII Leakage · Groundedness · Latency · Cost USD"]
    G2 --> AUD
    G2 --> UI
```

---

## Governance Matrix (Least-Privilege RBAC)

| Role (`role`) | Authorized SQL Tables | Document Scope (RAG Tags) | Financial Totals |
| :--- | :--- | :--- | :---: |
| **`analyst`** | `contratos`, `sla_entregas` | `public`, `operations` | Denied |
| **`manager`** | `contratos`, `sla_entregas`, `faturas` | `public`, `operations`, `commercial` | Allowed |
| **`executive`** | `contratos`, `sla_entregas`, `faturas`, `clientes` *(PII masked)* | `public`, `operations`, `commercial`, `executive` | Allowed |

---

## LGPD Privacy & Security Guardrails

| Layer | Mechanism | Behavior |
| :--- | :--- | :--- |
| **Pre-LLM (Input)** | `app/guardrails.py` (`mask_pii`) | Automatically masks **CPF, CNPJ, Email, Phone (`TELEFONE`), and Card (`CARTAO`)** tokens (`[CPF_MASKED_1]`, `[EMAIL_MASKED_1]`) before any downstream processing. |
| **Prompt Injection** | `detect_prompt_injection` | Blocks jailbreak attempts, system prompt extraction, and DDL/DML injection (`DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `bypass lgpd`). |
| **RAG Ingestion** | `app/rag_engine.py` | Masks all contracts and policies at indexing time and filters retrieval strictly by the RBAC profile's `allowed_doc_tags`. |
| **Read-Only SQL** | `app/sql_agent.py` | Enforces `SELECT`-only queries, validates referenced tables against `policy.allowed_tables`, and masks string cells returned from SQLite. |
| **Post-Generation (Evals)** | `app/evals.py` | Verifies `zero_pii_leakage == true`, computes `groundedness_score`, latency (`ms`), token/cost estimates (`USD`), and appends records to `data/audit_trail.jsonl`. |

> **Architecture Decision Record:** see [docs/ADR-001-lgpd-guardrails.md](./docs/ADR-001-lgpd-guardrails.md) for trade-offs between deterministic edge masking and LLM-based anonymization.

---

## Quickstart (Runs in 30 Seconds, No API Key Required)

### 1. Locally (Python 3.11+)
```bash
git clone https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd.git
cd enterprise-rag-sql-copilot-lgpd
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Open the **Interactive Dashboard** at `http://localhost:8000` (or the Swagger UI at `http://localhost:8000/docs`).

### 2. Via Docker Compose
```bash
docker compose up --build
```

### 3. Run Automated Tests (`pytest`)
```bash
pytest -v
```

---

## Sample API Request & Response (`POST /api/query`)

**Request (containing PII in the prompt):**
```json
{
  "question": "Qual o SLA médio de logística? Contato: joao@empresa.com CPF 123.456.789-00",
  "role": "analyst"
}
```

**Response (Sanitized + Grounded + Evals):**
```json
{
  "blocked": false,
  "role": "analyst",
  "sanitized_question": "Qual o SLA médio de logística? Contato: [EMAIL_MASKED_1] CPF [CPF_MASKED_1]",
  "entities_masked": { "CPF": 1, "EMAIL": 1 },
  "sql": "SELECT setor, ROUND(AVG(sla_pct), 2) AS sla_medio_pct, SUM(incidentes) AS total_incidentes FROM sla_entregas GROUP BY setor ORDER BY sla_medio_pct DESC LIMIT 10",
  "evals": {
    "latency_ms": 2.41,
    "estimated_cost_usd": 0.000081,
    "pii_masked_count": 2,
    "zero_pii_leakage": true,
    "groundedness_score": 1.0,
    "blocked": false
  }
}
```

---

## Project Structure

```text
enterprise-rag-sql-copilot-lgpd/
├── app/
│   ├── guardrails.py       # LGPD masking (CPF, CNPJ, Email, Phone, Card) + Anti-Injection
│   ├── rbac.py             # Least-Privilege policies (analyst, manager, executive)
│   ├── rag_engine.py       # In-memory TF-IDF retrieval with ingestion masking & tag filtering
│   ├── sql_agent.py        # Read-only NL-to-SQL with table allowlist & row cell masking
│   ├── evals.py            # Automated Evals (zero leakage, groundedness, FinOps) + JSONL audit
│   ├── main.py             # FastAPI API (/api/query, /api/audit, /api/health)
│   └── static/index.html   # Interactive executive dashboard (dark mode)
├── data/
│   ├── init_db.py          # B2B seed database (clientes, contratos, faturas, sla_entregas)
│   └── sample_contracts/   # Sample corporate contracts and commercial policies
├── docs/
│   └── ADR-001-lgpd-guardrails.md
├── tests/
│   └── test_guardrails_and_api.py
├── CONTRIBUTING.md
├── SECURITY.md
├── Dockerfile
└── docker-compose.yml
```

---

## Security & Contributing

- Security posture and responsible disclosure: [SECURITY.md](./SECURITY.md)
- Local setup and contribution workflow: [CONTRIBUTING.md](./CONTRIBUTING.md)

---

## Author

**Gabriel Cau** — Software Engineer & Generative AI (Python, RAG, AI Agents, MCP, Azure OpenAI, Copilot Studio & Power Platform)  
[LinkedIn](https://www.linkedin.com/in/gabrielcau/) · [GitHub](https://github.com/GabrielPVCau)
