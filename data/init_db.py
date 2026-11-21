"""Seeds a realistic B2B SQLite database (PostgreSQL-compatible schema) for local demo & tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def init_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY,
            razao_social TEXT NOT NULL,
            setor TEXT NOT NULL,
            contato_email TEXT NOT NULL,
            documento TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS contratos (
            id INTEGER PRIMARY KEY,
            codigo TEXT NOT NULL,
            setor TEXT NOT NULL,
            status TEXT NOT NULL,
            prazo_meses INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS faturas (
            id INTEGER PRIMARY KEY,
            contrato_id INTEGER NOT NULL,
            competencia TEXT NOT NULL,
            valor_brl REAL NOT NULL,
            FOREIGN KEY (contrato_id) REFERENCES contratos(id)
        );

        CREATE TABLE IF NOT EXISTS sla_entregas (
            id INTEGER PRIMARY KEY,
            setor TEXT NOT NULL,
            sla_pct REAL NOT NULL,
            incidentes INTEGER NOT NULL
        );
        """
    )

    if cur.execute("SELECT COUNT(*) FROM contratos").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO clientes (id, razao_social, setor, contato_email, documento) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "TransLog Sul S.A.", "Logística", "diretoria@translogsul.com.br", "12.345.678/0001-90"),
                (2, "FinCore Pagamentos Ltda.", "Serviços Financeiros", "risco@fincore.com.br", "98.765.432/0001-10"),
                (3, "Construtora Horizonte", "Construção Civil", "obras@horizonte.com.br", "45.678.912/0001-55"),
            ],
        )
        cur.executemany(
            "INSERT INTO contratos (id, codigo, setor, status, prazo_meses) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "CTR-2026-001", "Logística", "Ativo", 24),
                (2, "CTR-2026-002", "Serviços Financeiros", "Ativo", 36),
                (3, "CTR-2026-003", "Construção Civil", "Ativo", 18),
            ],
        )
        cur.executemany(
            "INSERT INTO faturas (id, contrato_id, competencia, valor_brl) VALUES (?, ?, ?, ?)",
            [
                (1, 1, "2026-10", 48500.00),
                (2, 1, "2026-11", 48500.00),
                (3, 2, "2026-10", 92000.00),
                (4, 2, "2026-11", 95000.00),
                (5, 3, "2026-11", 31200.00),
            ],
        )
        cur.executemany(
            "INSERT INTO sla_entregas (id, setor, sla_pct, incidentes) VALUES (?, ?, ?, ?)",
            [
                (1, "Logística", 99.4, 2),
                (2, "Serviços Financeiros", 99.8, 1),
                (3, "Construção Civil", 99.1, 3),
            ],
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_database(Path(__file__).resolve().parent / "enterprise_demo.db")
    print("Database seeded successfully.")
