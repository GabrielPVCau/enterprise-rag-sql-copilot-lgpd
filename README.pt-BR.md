[🇺🇸 English](README.md) · [🇧🇷 Português](README.pt-BR.md)

# Enterprise RAG + SQL Copilot — Guardrails LGPD, RBAC & FinOps Evals

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![CI](https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd/actions/workflows/ci.yml/badge.svg)](https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd/actions/workflows/ci.yml)
[![LGPD Compliant](https://img.shields.io/badge/LGPD-Zero%20PII%20Leakage-22c55e)](#guardrails-de-privacidade-lgpd--segurança)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate)](./LICENSE)

> **Arquitetura de Referência para IA Generativa Corporativa (Enterprise GenAI):** combina **RAG sobre documentos corporativos**, **consultas SQL read-only**, **mascaramento de PII sob LGPD antes da LLM**, **controle de acesso RBAC (*least-privilege*)** e **painel de Evals + FinOps em tempo real** com trilha de auditoria.

---

## Por que este projeto existe?

Em projetos reais de **Engenharia de Software e IA Generativa em Produção**, o principal bloqueador para colocar sistemas com LLMs no ar em empresas médias e grandes não é a qualidade do prompt — são **4 riscos corporativos**:

1. **Vazamento de Dados Sensíveis (LGPD):** envio acidental de CPF, CNPJ, e-mails, telefones ou dados financeiros para APIs externas de LLMs.
2. **Acesso Indevido a Dados Estruturados:** um analista operacional consultar tabelas financeiras ou executar `DROP`/`DELETE` via agente NL-to-SQL.
3. **Alucinação & Falta de Auditoria:** respostas sem fonte verificável e sem registro de quem consultou o quê.
4. **Custo Imprevisível (FinOps):** falta de visibilidade sobre latência e custo estimado por consulta antes de escalar para produção.

Este repositório demonstra, de forma executável e testável, como resolver os 4 problemas com uma arquitetura enxuta, determinística e pronta para evoluir em nuvem (**AWS / Azure / GCP**).

---

## Arquitetura de Referência

```mermaid
flowchart LR
    U["Usuário / Stakeholder<br/>(Role: analyst | manager | executive)"] --> UI["Dashboard Web / API FastAPI<br/>POST /api/query"]
    UI --> G1["1. Guardrails LGPD & Segurança<br/>PII Masking + Prompt Injection Blocker"]
    G1 -- "Bloqueado" --> AUD["Trilha de Auditoria<br/>JSONL + Evals"]
    G1 -- "Prompt Sanitizado" --> RBAC["2. Motor RBAC<br/>Least-Privilege Policy"]
    RBAC --> RAG["3a. RAG Documental<br/>Chunks Mascarados + Tag Scope"]
    RBAC --> SQL["3b. NL-to-SQL Read-Only<br/>SELECT Allowlist + Masking nas Células"]
    RAG --> SYN["4. Síntese Fundamentada<br/>(Local ou LLM via OpenRouter/AWS Bedrock)"]
    SQL --> SYN
    SYN --> G2["5. Post-Check & FinOps Evals<br/>Zero PII Leakage · Groundedness · Latência · Custo USD"]
    G2 --> AUD
    G2 --> UI
```

---

## Matriz de Governança (RBAC *Least-Privilege*)

| Perfil (`role`) | Tabelas SQL Autorizadas | Escopo Documental (RAG) | Totais Financeiros |
| :--- | :--- | :--- | :---: |
| **`analyst`** | `contratos`, `sla_entregas` | `public`, `operations` | Bloqueado |
| **`manager`** | `contratos`, `sla_entregas`, `faturas` | `public`, `operations`, `commercial` | Permitido |
| **`executive`** | `contratos`, `sla_entregas`, `faturas`, `clientes` *(PII mascarado)* | `public`, `operations`, `commercial`, `executive` | Permitido |

---

## Guardrails de Privacidade (LGPD) & Segurança

| Camada | Mecanismo Implementado | Comportamento |
| :--- | :--- | :--- |
| **Pré-LLM (Input)** | `app/guardrails.py` (`mask_pii`) | Mascara automaticamente **CPF, CNPJ, E-mail, Telefone e Cartão** (`[CPF_MASKED_1]`, `[EMAIL_MASKED_1]`) antes de qualquer processamento. |
| **Prompt Injection** | `detect_prompt_injection` | Bloqueia tentativas de *jailbreak*, extração de *system prompt* e injeção DDL/DML (`DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `bypass lgpd`). |
| **Ingestão RAG** | `app/rag_engine.py` | Todos os contratos/políticas são mascarados na indexação e filtrados por `allowed_doc_tags` do perfil RBAC. |
| **SQL Read-Only** | `app/sql_agent.py` | Permite estritamente `SELECT`, valida tabelas contra `policy.allowed_tables` e mascara células de texto retornadas pelo banco. |
| **Pós-Geração (Evals)** | `app/evals.py` | Verifica `zero_pii_leakage == true`, calcula `groundedness_score`, latência (`ms`), estimativa de tokens/custo (`USD`) e grava log em `data/audit_trail.jsonl`. |

> **Decisão Arquitetural Documentada:** veja [docs/ADR-001-lgpd-guardrails.md](./docs/ADR-001-lgpd-guardrails.md) para os trade-offs entre mascaramento determinístico na borda vs. anonimização baseada em LLM.

---

## Quickstart (Roda em 30 segundos, sem precisar de API Key)

### 1. Localmente (Python 3.11+)
```bash
git clone https://github.com/GabrielPVCau/enterprise-rag-sql-copilot-lgpd.git
cd enterprise-rag-sql-copilot-lgpd
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Acesse o **Dashboard Interativo** em `http://localhost:8000` (ou Swagger em `http://localhost:8000/docs`).

### 2. Via Docker Compose
```bash
docker compose up --build
```

### 3. Executar Testes Automatizados (`pytest`)
```bash
pytest -v
```

---

## Exemplo Real de Chamada & Resposta (`POST /api/query`)

**Requisição (com PII no prompt):**
```json
{
  "question": "Qual o SLA médio de logística? Contato: joao@empresa.com CPF 123.456.789-00",
  "role": "analyst"
}
```

**Resposta (Sanitizada + Fundamentada + Evals):**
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

## Estrutura do Projeto

```text
enterprise-rag-sql-copilot-lgpd/
├── app/
│   ├── guardrails.py       # Mascaramento LGPD (CPF, CNPJ, Email, Tel, Cartão) + Anti-Injection
│   ├── rbac.py             # Políticas Least-Privilege (analyst, manager, executive)
│   ├── rag_engine.py       # Retrieval TF-IDF com mascaramento na ingestão e filtro por tag
│   ├── sql_agent.py        # NL-to-SQL read-only com allowlist de tabelas e masking nas linhas
│   ├── evals.py            # Evals automáticos (zero leakage, groundedness, FinOps) + JSONL audit
│   ├── main.py             # API FastAPI (/api/query, /api/audit, /api/health)
│   └── static/index.html   # Dashboard executivo interativo (dark mode)
├── data/
│   ├── init_db.py          # Seed B2B (clientes, contratos, faturas, sla_entregas)
│   └── sample_contracts/   # Contratos e políticas corporativas de exemplo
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

## Segurança & Contribuições

- Política de segurança e divulgação responsável: [SECURITY.md](./SECURITY.md)
- Configuração local e fluxo de contribuição: [CONTRIBUTING.md](./CONTRIBUTING.md)

---

## Autor

**Gabriel Cau** — Engenheiro de Software & IA Generativa (Python, RAG, Agentes de IA, MCP, Azure OpenAI, Copilot Studio & Power Platform)  
[LinkedIn](https://www.linkedin.com/in/gabrielcau/) · [GitHub](https://github.com/GabrielPVCau)
