#!/usr/bin/env python3
"""
Monta o caso 02 (Vendas e Metas): lê os CSVs de ../../dados, resume as
vendas por loja e dia e por vendedor e mês, e grava index.html com os
dados embutidos.

    python build.py

Antes de gravar, confere que a soma por vendedor bate com a soma por loja,
loja a loja e mês a mês, e que a meta da loja é a soma das metas dos
vendedores.
"""

import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parent.parent / "dados"
sys.path.insert(0, str(AQUI.parent.parent / "gerador"))
from gerar_base import liquidacao_ou_black_friday  # noqa: E402  mesma regra que plantou o evento

FONTE = AQUI / "painel.src.html"
SAIDA = AQUI / "index.html"
LIMITE_POLITICA = 1000  # 10% em pontos-base


def ler(nome):
    with open(DADOS / (nome + ".csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def centavos(texto):
    return int(texto.replace(",", ""))


def bp(texto):
    return int(texto.replace(",", ""))  # "0,1500" -> 1500


def main():
    lojas = ler("dim_loja")
    vendedores = ler("dim_vendedor")
    cal = ler("dim_calendario")
    ids_loja = [l["id_loja"] for l in lojas]
    dias = [c["data"] for c in cal]
    i_dia = {d: i for i, d in enumerate(dias)}
    inicio = date.fromisoformat(dias[0])
    comps = sorted({c["competencia"] for c in cal})
    i_comp = {c: i for i, c in enumerate(comps)}

    # dia x loja: venda, devolução, cupons, peças, bruto, desconto
    dia = {lj: [[0] * 6 for _ in dias] for lj in ids_loja}
    # vendedor x mês: venda, devolução, cupons, peças, bruto, desconto, itens fora, excesso, meta, comissão, itens
    vm = defaultdict(lambda: [[0] * 11 for _ in comps])
    cache_regra = {}
    for v in ler("fato_venda"):
        d, lj, vid = v["data"], v["id_loja"], v["id_vendedor"]
        liq, bruto, desc, qtd = centavos(v["valor_liquido"]), centavos(v["valor_bruto"]), centavos(v["valor_desconto"]), int(v["quantidade"])
        cupom_novo = v["item"] == "1"
        r = dia[lj][i_dia[d]]
        r[0] += liq; r[2] += cupom_novo; r[3] += qtd; r[4] += bruto; r[5] += desc
        m = vm[vid][i_comp[d[:7]]]
        m[0] += liq; m[2] += cupom_novo; m[3] += qtd; m[4] += bruto; m[5] += desc; m[10] += 1
        if bp(v["desconto_pct"]) > LIMITE_POLITICA:
            chave = (d, v["sku"].split("-")[0])
            if chave not in cache_regra:
                cache_regra[chave] = liquidacao_ou_black_friday(date.fromisoformat(d), v["sku"])
            if not cache_regra[chave]:
                m[6] += 1
                m[7] += desc - (bruto * LIMITE_POLITICA + 5000) // 10000
    for dv in ler("fato_devolucao"):
        valor = centavos(dv["valor"])
        dia[dv["id_loja"]][i_dia[dv["data"]]][1] += valor
        vm[dv["id_vendedor"]][i_comp[dv["data"][:7]]][1] += valor
    for mt in ler("fato_meta"):
        vm[mt["id_vendedor"]][i_comp[mt["competencia"]]][8] += centavos(mt["meta_valor"])
    for fl in ler("fato_folha"):
        vm[fl["id_vendedor"]][i_comp[fl["competencia"]]][9] += centavos(fl["comissao"])

    # conferência: vendedores somam o mesmo que as lojas, mês a mês
    loja_de = {v["id_vendedor"]: v["id_loja"] for v in vendedores}
    por_loja_v, por_loja_d = defaultdict(int), defaultdict(int)
    for vid, meses in vm.items():
        for i, m in enumerate(meses):
            por_loja_v[(loja_de[vid], i)] += m[0] - m[1]
    for lj in ids_loja:
        for i, r in enumerate(dia[lj]):
            por_loja_d[(lj, i_comp[dias[i][:7]])] += r[0] - r[1]
    for k in set(por_loja_v) | set(por_loja_d):
        assert por_loja_v.get(k, 0) == por_loja_d.get(k, 0), ("vendedor x loja não bate", k)
    meta_loja = defaultdict(int)
    for mt in ler("fato_meta"):
        meta_loja[(mt["id_loja"], mt["competencia"])] += centavos(mt["meta_valor"])
    meta_v = defaultdict(int)
    for vid, meses in vm.items():
        for i, m in enumerate(meses):
            meta_v[(loja_de[vid], comps[i])] += m[8]
    assert all(meta_v[k] == v for k, v in meta_loja.items()), "meta da loja não é a soma dos vendedores"

    dados = {
        "empresa": json.load(open(DADOS / "eventos_plantados.json", encoding="utf-8"))["empresa"],
        "inicio": dias[0],
        "comps": comps,
        "lojas": [[l["id_loja"], l["nome"], l["tipo"], l["data_abertura"]] for l in lojas],
        "eventos": [[i, c["evento"] or c["feriado"]] for i, c in enumerate(cal) if c["evento"] or c["feriado"]],
        "dia": dia,
        "vend": [[v["id_vendedor"], v["nome"], v["id_loja"], v["cargo"], v["data_admissao"], v["data_desligamento"]]
                 for v in vendedores if v["id_vendedor"] in vm or (v["data_desligamento"] or "9999") >= dias[0]],
        # só os meses com movimento: [índice do mês, 10 números]
        "vm": {vid: [[i] + m for i, m in enumerate(meses) if any(m)] for vid, meses in vm.items()},
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    comum = AQUI.parent / "comum"
    html = (FONTE.read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    SAIDA.write_text(html, encoding="utf-8")
    fora = sum(m[6] for ms in vm.values() for m in ms)
    print("index.html: %.0f KB · %d vendedores · %d itens fora da política · vendedor x loja e metas conferem"
          % (len(html.encode("utf-8")) / 1024, len(dados["vm"]), fora))


if __name__ == "__main__":
    main()
