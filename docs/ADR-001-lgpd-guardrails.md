# ADR-001: Mascaramento Determinístico de PII (LGPD) na Borda Antes da LLM

- **Status:** Aceito
- **Data:** 2026-11-21
- **Contexto:** Empresas B2B que adotam copilotos de IA (RAG + SQL) exigem garantia auditável de que dados pessoais e sensíveis (CPF, CNPJ, e-mail, telefone, cartão) nunca sejam enviados em texto claro a provedores externos de LLM.

## Decisão
Adotar uma camada determinística de **Guardrails na borda (`app/guardrails.py`)** executada em três pontos:
1. **Ingestão de documentos RAG** (chunks já nascem mascarados);
2. **Entrada do usuário (`POST /api/query`)** + bloqueio de *prompt injection*;
3. **Saída de consultas SQL read-only** + validação pós-geração (`verify_zero_pii_leakage`).

## Alternativas Consideradas
- **Usar uma segunda LLM para anonimizar PII:** descartada por introduzir latência extra (300–800 ms), custo adicional de tokens e risco probabilístico de falha.
- **Confiar apenas em instruções no *system prompt*:** descartada por não impedir que o dado saia da rede corporativa rumo à API da LLM.

## Consequências
- **Positivas:** Latência sub-milissegundo, custo zero de inferência para segurança, 100% testável em CI/CD (`pytest`) e trilha de auditoria verificável (`data/audit_trail.jsonl`).
- **Trade-offs:** Padrões de nomes próprios não estruturados exigem evolução futura com NER local (ex.: Presidio/spaCy on-premise) em cenários de altíssima sensibilidade.
