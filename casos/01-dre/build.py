#!/usr/bin/env python3
"""
Monta o caso 01 (DRE comparativo): lê os CSVs de ../../dados, resume os
lançamentos e grava index.html com os dados embutidos.

    python build.py

A página fica num arquivo só, para abrir com dois cliques, hospedar no site
ou publicar como artifact. Antes de gravar, confere que a receita da DRE
bate com a soma das vendas.
"""

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parent.parent / "dados"
FONTE = AQUI / "painel.src.html"
SAIDA = AQUI / "index.html"


def ler(nome):
    with open(DADOS / (nome + ".csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def centavos(texto):
    return int(texto.replace(",", ""))  # "1234,56" -> 123456 ; "-0,05" -> -5


def main():
    lojas = ler("dim_loja")
    contas = ler("dim_conta")
    lanc = ler("fato_lancamento")

    ids_loja = [l["id_loja"] for l in lojas]
    cods = [c["codigo_conta"] for c in contas]
    comps = sorted({l["competencia"] for l in lanc})

    dre = {lj: [[0] * len(cods) for _ in comps] for lj in ids_loja}
    historicos, linhas = [], []
    for l in lanc:
        i_comp, i_conta = comps.index(l["competencia"]), cods.index(l["codigo_conta"])
        valor = centavos(l["valor"])
        dre[l["id_loja"]][i_comp][i_conta] += valor
        base = re.sub(r" [a-z]{3}/\d{4}$", "", l["historico"])  # o mês sai do histórico e volta na tela
        if base not in historicos:
            historicos.append(base)
        linhas.append([int(l["id_lancamento"]), l["data"], ids_loja.index(l["id_loja"]), i_conta,
                       historicos.index(base), l["documento"], valor])

    # conferência: receita bruta da DRE = soma de valor_liquido das vendas
    vendas = defaultdict(int)
    for v in ler("fato_venda"):
        vendas[(v["id_loja"], v["data"][:7])] += centavos(v["valor_liquido"])
    i_rec = cods.index("1.1")
    for lj in ids_loja:
        for i, comp in enumerate(comps):
            assert dre[lj][i][i_rec] == vendas[(lj, comp)], ("receita não bate", lj, comp)

    with open(DADOS / "eventos_plantados.json", encoding="utf-8") as f:
        empresa = json.load(f)["empresa"]

    # só os gerentes: o tour cruza a queda de uma loja com a troca de gerente
    gerentes = [[v["id_loja"], v["data_admissao"], v["data_desligamento"]]
                for v in ler("dim_vendedor") if v["cargo"] == "Gerente"]

    dados = {
        "empresa": empresa,
        "lojas": [[l["id_loja"], l["nome"], l["tipo"], l["data_abertura"]] for l in lojas],
        "contas": [[c["codigo_conta"], c["conta"], c["grupo"], int(c["ordem_grupo"])] for c in contas],
        "comps": comps,
        "dre": dre,
        "hist": historicos,
        "lanc": linhas,
        "gerentes": gerentes,
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    comum = AQUI.parent / "comum"
    html = (FONTE.read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    SAIDA.write_text(html, encoding="utf-8")
    print("index.html: %.0f KB, %d lançamentos, receita confere com as vendas em %d lojas x %d meses"
          % (len(html.encode("utf-8")) / 1024, len(linhas), len(ids_loja), len(comps)))


if __name__ == "__main__":
    main()
