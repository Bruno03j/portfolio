#!/usr/bin/env python3
"""
Monta o caso 04 (Plano de compras por categoria, com grade): roda as consultas
de sql/ no banco SQLite da base (casos/comum/carregar_sqlite.py) e grava
index.html com os resultados e o texto das próprias consultas.

    python -I build.py

Conferências antes de gravar:
- a ruptura calculada em SQL (02) é igual, loja a loja e produto a produto, à
  calculada em Python no caso 03;
- recebido + transferências − vendido − outlet = 0 em toda loja × produto
  (coleção encerrada não deixa saldo na loja);
- a página recalcula o plano com os parâmetros padrão e compara com a consulta 04.
"""

import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "comum"))
from carregar_sqlite import conectar  # noqa: E402

FONTE = AQUI / "painel.src.html"
SAIDA = AQUI / "index.html"
PARAMETROS = {"crescimento": 0.05, "sobra": 0.10, "inflacao": 0.05}


def consulta(nome):
    return (AQUI / "sql" / nome).read_text(encoding="utf-8")


def sem_ordem(sql):
    """Tira o ORDER BY final (o que começa no início da linha), não o de dentro de janelas."""
    return re.sub(r"\nORDER BY [^\n]*\s*$", "", sql.strip().rstrip(";"))


def main():
    con = conectar()
    sqls = {n: consulta(n) for n in ("01_desempenho.sql", "02_ruptura.sql", "03_grade.sql", "04_otb.sql")}
    con.execute("DROP TABLE IF EXISTS temp.desempenho")
    con.execute("DROP TABLE IF EXISTS temp.ruptura")
    con.execute("CREATE TEMP TABLE desempenho AS " + sem_ordem(sqls["01_desempenho.sql"]))
    con.execute("CREATE TEMP TABLE ruptura AS " + sem_ordem(sqls["02_ruptura.sql"]))

    cols_d = [c[1] for c in con.execute("PRAGMA temp.table_info(desempenho)")]
    desemp = con.execute("SELECT * FROM desempenho ORDER BY id_loja, sku").fetchall()
    rup = {(r[0], r[1]): r[2:] for r in con.execute("SELECT * FROM ruptura")}
    grade = con.execute(sem_ordem(sqls["03_grade.sql"])).fetchall()
    cur = con.execute(sqls["04_otb.sql"], PARAMETROS)
    cols_otb = [c[0] for c in cur.description]
    otb = cur.fetchall()

    # 1. saldo zero no fim: tudo o que chegou foi vendido ou foi para o outlet
    for r in desemp:
        d = dict(zip(cols_d, r))
        assert d["recebido_cd"] + d["transferencia_liquida"] - d["vendido"] - d["outlet"] == 0, ("sobra saldo", d)

    # 2. ruptura em SQL = ruptura em Python (caso 03)
    html3 = (AQUI.parent / "03-estoque" / "index.html").read_text(encoding="utf-8")
    d3 = json.JSONDecoder().raw_decode(html3[html3.index("const D = ") + len("const D = "):])[0]
    conferidos = 0
    for (lj, sku), (dias_rup, dias_com, vend_com, perdida) in rup.items():
        py = d3["est"][sku][lj]
        dias_py = sum(dias for _, dias in py[4])
        assert dias_rup == dias_py, ("ruptura SQL x Python", lj, sku, dias_rup, dias_py)
        assert abs(perdida - dias_py * py[5]) < 0.1 + dias_py * 0.0006, ("venda perdida", lj, sku)
        conferidos += 1

    lojas = [list(r) for r in con.execute("SELECT id_loja, nome, tipo, data_abertura FROM dim_loja ORDER BY id_loja")]
    prod = {r[0]: r[1] for r in con.execute("SELECT sku, descricao FROM dim_produto WHERE colecao IN ('OI25','OI26')")}
    with open(AQUI.parent.parent / "dados" / "eventos_plantados.json", encoding="utf-8") as f:
        empresa = json.load(f)["empresa"]
    sys.path.insert(0, str(AQUI.parent.parent / "gerador"))
    from gerar_base import TAMANHOS, CURVA_PADRAO

    linhas = []
    for r in desemp:
        x = rup.get((r[0], r[1]), (0, 0, 0, 0))
        linhas.append(list(r) + list(x))
    dados = {
        "empresa": empresa, "lojas": lojas, "prod": prod,
        "cols": cols_d + ["dias_ruptura", "dias_com_estoque", "vendido_com_estoque", "venda_perdida"],
        "linhas": linhas, "grade": [list(g) for g in grade],
        "otb_sql": {"cols": cols_otb, "linhas": [list(o) for o in otb]},
        "param": PARAMETROS, "tamanhos": list(TAMANHOS), "curva_padrao": list(CURVA_PADRAO),
        "sql": sqls,
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    comum = AQUI.parent / "comum"
    html = (FONTE.read_text(encoding="utf-8").replace("/*DADOS*/null", texto.replace("</", "<\\/"))
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    SAIDA.write_text(html, encoding="utf-8")
    print("index.html: %.0f KB · %d linhas loja x produto · ruptura SQL = Python em %d pares · %d categorias no plano"
          % (len(html.encode("utf-8")) / 1024, len(linhas), conferidos, len(otb)))
    for o in otb:
        print("  ", dict(zip(cols_otb, o)))


if __name__ == "__main__":
    main()
