#!/usr/bin/env python3
"""
Monta o caso 05 (Release de resultados): roda as consultas de sql/ no banco
SQLite da base e grava index.html com os resultados e o texto das consultas.

    python -I build.py

Conferências antes de gravar:
- a receita de vendas (consulta 01) é igual à conta 1.1 da DRE (consulta 03),
  loja a loja e mês a mês;
- a consulta 05 (manchete de cada trimestre) bate com a soma da consulta 01;
- a página recalcula a manchete e mostra se confere com a consulta 05.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "comum"))
from carregar_sqlite import conectar  # noqa: E402

FONTE = AQUI / "painel.src.html"
SAIDA = AQUI / "index.html"
NOMES = ["01_vendas_mes.sql", "02_categoria_mes.sql", "03_dre_mes.sql", "04_estoque_mes.sql", "05_manchete.sql"]
TRIMESTRES = {"1T26": ("2026-01", "2026-03"), "2T26": ("2026-04", "2026-06"),
              "3T26": ("2026-07", "2026-09"), "4T26": ("2026-10", "2026-12")}


def tabela(con, sql, param=None):
    cur = con.execute(sql, param or {})
    return [c[0] for c in cur.description], [list(r) for r in cur.fetchall()]


def main():
    con = conectar()
    sqls = {n: (AQUI / "sql" / n).read_text(encoding="utf-8") for n in NOMES}
    vendas = tabela(con, sqls["01_vendas_mes.sql"])
    categoria = tabela(con, sqls["02_categoria_mes.sql"])
    dre = tabela(con, sqls["03_dre_mes.sql"])
    estoque = tabela(con, sqls["04_estoque_mes.sql"])
    manchete = {t: dict(zip(*[[c[0] for c in con.execute(sqls["05_manchete.sql"], {"ini": a, "fim": b}).description],
                              con.execute(sqls["05_manchete.sql"], {"ini": a, "fim": b}).fetchone()]))
                for t, (a, b) in TRIMESTRES.items()}

    # 1. vendas = conta 1.1 da DRE, loja a loja e mês a mês
    cv, cd = vendas[0], dre[0]
    rec = {(r[cv.index("id_loja")], r[cv.index("mes")]): r[cv.index("receita")] for r in vendas[1]}
    d11 = defaultdict(int)
    for r in dre[1]:
        if r[cd.index("codigo_conta")] == "1.1":
            d11[(r[cd.index("id_loja")], r[cd.index("mes")])] += r[cd.index("valor")]
    for k in set(rec) | set(d11):
        assert rec.get(k, 0) == d11.get(k, 0), ("vendas x DRE 1.1", k)
    # 2. manchete (05) = soma da consulta 01 no trimestre
    for t, (a, b) in TRIMESTRES.items():
        soma = sum(v for (lj, m), v in rec.items() if a <= m <= b)
        assert manchete[t]["receita"] == soma, ("manchete x vendas", t)

    lojas = [list(r) for r in con.execute(
        "SELECT id_loja, nome, tipo, area_m2, data_abertura FROM dim_loja ORDER BY id_loja")]
    eventos = {r[0]: r[1] for r in con.execute(
        "SELECT competencia, GROUP_CONCAT(DISTINCT evento) FROM dim_calendario WHERE evento <> '' GROUP BY competencia")}
    with open(AQUI.parent.parent / "dados" / "eventos_plantados.json", encoding="utf-8") as f:
        empresa = json.load(f)["empresa"]

    dados = {
        "empresa": empresa, "lojas": lojas, "eventos": eventos, "trimestres": TRIMESTRES,
        "vendas": {"cols": vendas[0], "linhas": vendas[1]},
        "categoria": {"cols": categoria[0], "linhas": categoria[1]},
        "dre": {"cols": dre[0], "linhas": dre[1]},
        "estoque": {"cols": estoque[0], "linhas": estoque[1]},
        "manchete_sql": manchete, "sql": sqls,
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    comum = AQUI.parent / "comum"
    html = (FONTE.read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    SAIDA.write_text(html, encoding="utf-8")
    print("index.html: %.0f KB · vendas = DRE 1.1 em %d loja x mês · manchete SQL conferida em %d trimestres"
          % (len(html.encode("utf-8")) / 1024, len(rec), len(TRIMESTRES)))
    for t, m in manchete.items():
        sss = 100 * (m["receita_comparavel"] / m["receita_comparavel_ano_anterior"] - 1)
        print("  %s receita %.0f mil · SSS %+.1f%% · margem bruta %.1f%% · EBITDA %.0f mil · ajustado %.0f mil" % (
            t, m["receita"] / 1e5, sss, 100 * m["lucro_bruto"] / m["receita_liquida"], m["ebitda"] / 1e5, m["ebitda_ajustado"] / 1e5))


if __name__ == "__main__":
    main()
