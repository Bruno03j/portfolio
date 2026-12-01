#!/usr/bin/env python3
"""
Monta o caso 03 (Estoque e Transferências): reconstrói o saldo diário de cada
loja x produto a partir de entradas, transferências, vendas e devoluções,
resume por mês e grava index.html com os dados embutidos.

    python -I build.py

Conferências antes de gravar:
- o saldo reconstruído no fim de cada mês é igual ao fato_estoque_mensal;
- nenhum saldo diário fica negativo.

Ruptura = dia em que a loja vendeu alguma coisa (estava aberta), o produto
estava em venda fora da liquidação, já tinha chegado à loja e o saldo do fim
do dia era zero. Venda perdida estimada = dias de ruptura x venda média por
dia com estoque, do mesmo produto na mesma loja.
"""

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parent.parent / "dados"
FONTE = AQUI / "painel.src.html"
SAIDA = AQUI / "index.html"


def ler(nome):
    with open(DADOS / (nome + ".csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def centavos(texto):
    return int(texto.replace(",", ""))


def main():
    lojas = ler("dim_loja")
    produtos = ler("dim_produto")
    cal = ler("dim_calendario")
    dias = [date.fromisoformat(c["data"]) for c in cal]
    inicio, fim = dias[0], dias[-1]
    comps = sorted({c["competencia"] for c in cal})
    i_comp = {c: i for i, c in enumerate(comps)}
    prod = {p["sku"]: p for p in produtos}

    def fim_mes(d):
        return (date(d.year + (d.month == 12), d.month % 12 + 1, 1) - timedelta(days=1))

    def em_venda(sku, d):
        p = prod[sku]
        if p["colecao"] == "BAS":
            return True
        ini, fv = date.fromisoformat(p["inicio_venda"]), date.fromisoformat(p["fim_venda"])
        return ini <= d <= fv and not (d.year == fv.year and d.month == fv.month)  # liquidação fica de fora

    delta = defaultdict(lambda: defaultdict(int))   # (loja, sku) -> data -> variação do saldo
    vendido = defaultdict(lambda: defaultdict(int))  # (loja, sku) -> data -> peças vendidas (líquidas de devolução)
    entrou = defaultdict(lambda: defaultdict(int))   # (loja, sku) -> mês -> peças que chegaram do CD
    aberta = set()                                   # (loja, data) com venda
    for e in ler("fato_entrada_estoque"):
        k, d = (e["id_loja"], e["sku"]), date.fromisoformat(e["data"])
        delta[k][d] += int(e["quantidade"])
        entrou[k][i_comp[e["data"][:7]]] += int(e["quantidade"])
    transf = ler("fato_transferencia")
    for t in transf:
        q = int(t["quantidade"])
        delta[(t["id_loja_origem"], t["sku"])][date.fromisoformat(t["data_envio"])] -= q
        if t["data_recebimento"]:
            delta[(t["id_loja_destino"], t["sku"])][date.fromisoformat(t["data_recebimento"])] += q
    for v in ler("fato_venda"):
        k, d, q = (v["id_loja"], v["sku"]), date.fromisoformat(v["data"]), int(v["quantidade"])
        delta[k][d] -= q
        vendido[k][d] += q
        aberta.add((v["id_loja"], d))
    for dv in ler("fato_devolucao"):
        k, d, q = (dv["id_loja"], dv["sku"]), date.fromisoformat(dv["data"]), int(dv["quantidade"])
        delta[k][d] += q
        vendido[k][d] -= q
    saiu = defaultdict(lambda: defaultdict(int))     # (loja, sku) -> mês -> peças enviadas ao outlet
    for o in ler("fato_saida_outlet"):
        k, q = (o["id_loja"], o["sku"]), int(o["quantidade"])
        delta[k][date.fromisoformat(o["data"])] -= q
        saiu[k][i_comp[o["data"][:7]]] += q

    esperado = {(e["id_loja"], e["sku"], e["competencia"]): int(e["quantidade"]) for e in ler("fato_estoque_mensal")}

    saida = defaultdict(dict)
    conferidos = 0
    for (lj, sku) in sorted(delta):
        saldo, chegou = 0, False
        est, ven, rup = [0] * len(comps), [0] * len(comps), [0] * len(comps)
        dias_com, vend_com = 0, 0
        for d in dias:
            saldo += delta[(lj, sku)].get(d, 0)
            assert saldo >= 0, ("saldo negativo", lj, sku, d)
            if saldo > 0:
                chegou = True
            c = i_comp["%04d-%02d" % (d.year, d.month)]
            ven[c] += vendido[(lj, sku)].get(d, 0)
            if (lj, d) in aberta and em_venda(sku, d) and chegou:
                if saldo == 0:
                    rup[c] += 1
                else:
                    dias_com += 1
                    vend_com += vendido[(lj, sku)].get(d, 0)
            if d == fim_mes(d) or d == fim:
                est[c] = saldo
                assert saldo == esperado.get((lj, sku, comps[c]), 0), ("estoque não bate", lj, sku, comps[c])
                conferidos += 1
        usados = [i for i in range(len(comps)) if est[i] or ven[i] or rup[i] or entrou[(lj, sku)].get(i) or saiu[(lj, sku)].get(i)]
        if not usados:
            continue
        o, u = usados[0], usados[-1] + 1
        saida[sku][lj] = [o, est[o:u], ven[o:u], sorted(entrou[(lj, sku)].items()),
                          [[i, r] for i, r in enumerate(rup) if r], round(vend_com / dias_com, 3) if dias_com else 0,
                          sorted(saiu[(lj, sku)].items())]

    # venda do destino nos 30 dias depois de a transferência chegar
    linhas_t = []
    for t in transf:
        dest, sku, rec = t["id_loja_destino"], t["sku"], t["data_recebimento"]
        v30 = 0
        if rec:
            r = date.fromisoformat(rec)
            v30 = sum(q for d, q in vendido[(dest, sku)].items() if r < d <= r + timedelta(days=30))
        linhas_t.append([int(t["id_transferencia"]), sku, int(t["quantidade"]), t["id_loja_origem"], dest,
                         t["data_envio"], rec, v30])

    dados = {
        "empresa": json.load(open(DADOS / "eventos_plantados.json", encoding="utf-8"))["empresa"],
        "comps": comps,
        "dias_mes": [fim_mes(date(int(c[:4]), int(c[5:]), 1)).day for c in comps],
        "lojas": [[l["id_loja"], l["nome"], l["tipo"], l["data_abertura"]] for l in lojas],
        "prod": [[p["sku"], p["descricao"], p["categoria"], p["colecao"], p["inicio_venda"], p["fim_venda"],
                  centavos(p["preco_tabela"]), centavos(p["custo_unitario"])] for p in produtos],
        "est": saida,
        "transf": linhas_t,
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    comum = AQUI.parent / "comum"
    html = (FONTE.read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    SAIDA.write_text(html, encoding="utf-8")
    print("index.html: %.0f KB · %d pares loja x produto · %d saldos de fim de mês conferidos · %d transferências"
          % (len(html.encode("utf-8")) / 1024, sum(len(v) for v in saida.values()), conferidos, len(linhas_t)))


if __name__ == "__main__":
    main()
