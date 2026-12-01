#!/usr/bin/env python3
"""
Carrega os CSVs de ../../dados num banco SQLite (dados/arvoredo.db), com os
tipos certos: dinheiro em centavos (INTEGER), percentuais em pontos-base
(INTEGER), datas em texto ISO (aaaa-mm-dd). Os tipos vêm do próprio gerador
(gerar_base.TABELAS), então banco e CSV nunca divergem.

    python -I carregar_sqlite.py          # recria o banco
    from carregar_sqlite import conectar  # abre (e recria se os CSVs mudaram)

Só biblioteca padrão: o SQLite já vem com o Python.
"""

import csv
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
DADOS = RAIZ / "dados"
BANCO = DADOS / "arvoredo.db"
sys.path.insert(0, str(RAIZ / "gerador"))
from gerar_base import TABELAS  # noqa: E402

TIPO_SQL = {"t": "TEXT", "d": "TEXT", "i": "INTEGER", "m": "INTEGER", "p": "INTEGER"}
INDICES = [
    "CREATE INDEX ix_venda_sku ON fato_venda (sku)",
    "CREATE INDEX ix_venda_loja_data ON fato_venda (id_loja, data)",
    "CREATE INDEX ix_dev_sku ON fato_devolucao (sku)",
    "CREATE INDEX ix_ent_sku ON fato_entrada_estoque (sku)",
    "CREATE INDEX ix_est_sku ON fato_estoque_mensal (sku)",
]


def _valor(tipo, texto):
    if texto == "":
        return None
    if tipo in ("m", "p"):
        return int(texto.replace(",", ""))  # "1234,56" -> 123456 ; "0,1500" -> 1500
    if tipo == "i":
        return int(texto)
    return texto


def criar(destino=BANCO):
    if destino.exists():
        destino.unlink()
    con = sqlite3.connect(destino)
    for nome, spec in TABELAS.items():
        con.execute("CREATE TABLE %s (%s)" % (nome, ", ".join("%s %s" % (c, TIPO_SQL[t]) for c, t in spec)))
        with open(DADOS / (nome + ".csv"), encoding="utf-8-sig", newline="") as f:
            leitor = csv.reader(f, delimiter=";")
            assert next(leitor) == [c for c, _ in spec], ("colunas do CSV diferentes do gerador", nome)
            linhas = ([_valor(t, v) for (_, t), v in zip(spec, linha)] for linha in leitor)
            con.executemany("INSERT INTO %s VALUES (%s)" % (nome, ",".join("?" * len(spec))), linhas)
    for sql in INDICES:
        con.execute(sql)
    con.commit()
    return con


def conectar():
    """Abre o banco; recria se algum CSV for mais novo que ele."""
    if not BANCO.exists() or any(p.stat().st_mtime > BANCO.stat().st_mtime for p in DADOS.glob("*.csv")):
        criar().close()
    return sqlite3.connect(BANCO)


if __name__ == "__main__":
    con = criar()
    for nome in TABELAS:
        print("%-22s %8d linhas" % (nome, con.execute("SELECT COUNT(*) FROM %s" % nome).fetchone()[0]))
    print("Banco:", BANCO)
