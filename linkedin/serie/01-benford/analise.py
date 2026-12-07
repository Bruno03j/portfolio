"""
Do artigo à planilha #1: Lei de Benford na base da Arvoredo Moda.

Roda os testes do Nigrini (primeiro dígito, segundo dígito, dois primeiros
dígitos, soma, números redondos, duplicados e maior/segundo maior por
fornecedor) em cada tipo de dado da base e grava resultados.json, que a
página do carrossel lê.

Uso: python -I analise.py   (lê ../../../dados)
"""

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parent.parent.parent / "dados"
B1 = {d: math.log10(1 + 1 / d) for d in range(1, 10)}
B2 = {d: sum(math.log10(1 + 1 / (10 * k + d)) for k in range(1, 10)) for d in range(10)}
BF2 = {d: math.log10(1 + 1 / d) for d in range(10, 100)}
LIM1 = (0.006, 0.012, 0.015)       # Nigrini (2012): próxima, aceitável, marginal
LIMF2 = (0.0012, 0.0018, 0.0022)
FAIXAS = ("próxima", "aceitável", "marginal", "fora")


def ler(nome):
    with open(DADOS / nome, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def num(s):
    return float(s.replace(",", ".")) if s else None


def dois(v):
    s = "%.10e" % abs(v)
    return int(s[0] + s[2])


def faixa(m, lim):
    return FAIXAS[sum(m > x for x in lim)]


def z(o, p, n):
    return (abs(o - p) - 1 / (2 * n)) / math.sqrt(p * (1 - p) / n)


def testar(rotulo, vals):
    vals = [abs(v) for v in vals if v is not None and abs(v) >= 10]
    n = len(vals)
    f2 = Counter(dois(v) for v in vals)
    d1 = Counter(k // 10 for k in f2.elements())
    sd = Counter(k % 10 for k in f2.elements())
    obs1 = {d: d1[d] / n for d in B1}
    obsf2 = {d: f2[d] / n for d in BF2}
    mad1 = sum(abs(obs1[d] - B1[d]) for d in B1) / 9
    madf2 = sum(abs(obsf2[d] - BF2[d]) for d in BF2) / 90
    mad2 = sum(abs(sd[d] / n - B2[d]) for d in B2) / 10
    qui1 = sum((d1[d] - n * B1[d]) ** 2 / (n * B1[d]) for d in B1)
    # desvio médio esperado só pelo acaso, com uma base perfeitamente Benford deste tamanho
    acaso1 = sum(math.sqrt(2 * p * (1 - p) / (math.pi * n)) for p in B1.values()) / 9
    acasof2 = sum(math.sqrt(2 * p * (1 - p) / (math.pi * n)) for p in BF2.values()) / 90
    picos = sorted(({"digitos": d, "obs": f2[d], "esp": round(n * BF2[d], 1), "z": round(z(obsf2[d], BF2[d], n), 2)}
                    for d in BF2 if obsf2[d] > BF2[d] and z(obsf2[d], BF2[d], n) > 1.96), key=lambda x: -x["z"])
    soma = defaultdict(float)
    for v in vals:
        soma[dois(v)] += v
    total = sum(soma.values())
    soma_top = sorted(({"digitos": d, "pct": round(100 * soma[d] / total, 2)} for d in BF2), key=lambda x: -x["pct"])[:5]
    redondos = sum(1 for v in vals if round(v, 2) % 100 == 0) / n
    ordens = math.log10(max(vals)) - math.log10(min(vals))
    print("%-34s n=%6d  MAD1=%.4f (%s, acaso %.4f)  MADF2=%.5f (%s, acaso %.5f)  picos=%s"
          % (rotulo, n, mad1, faixa(mad1, LIM1), acaso1, madf2, faixa(madf2, LIMF2), acasof2,
             [(p["digitos"], p["z"]) for p in picos[:4]]))
    return {"rotulo": rotulo, "n": n, "distintos": len(set(round(v, 2) for v in vals)),
            "ordens_de_grandeza": round(ordens, 1), "pct_redondos": round(100 * redondos, 1),
            "primeiro": {str(d): round(obs1[d], 4) for d in B1},
            "mad1": round(mad1, 4), "faixa1": faixa(mad1, LIM1), "acaso1": round(acaso1, 4), "qui1": round(qui1, 1),
            "mad2": round(mad2, 4),
            "dois": {str(d): round(obsf2[d], 5) for d in BF2},
            "madf2": round(madf2, 5), "faixaf2": faixa(madf2, LIMF2), "acasof2": round(acasof2, 5),
            "picos": picos[:8], "soma_top": soma_top}


def main():
    venda = ler("fato_venda.csv")
    cupom = defaultdict(float)
    for r in venda:
        cupom[(r["id_loja"], r["id_cupom"])] += num(r["valor_liquido"])
    lanc = ler("fato_lancamento.csv")
    cp = ler("fato_conta_pagar.csv")
    forn = {f["id_fornecedor"]: f for f in ler("dim_fornecedor.csv")}
    v = lambda cond: [num(r["valor"]) for r in cp if cond(r)]

    testes = [
        testar("Venda por item", [num(r["valor_liquido"]) for r in venda]),
        testar("Venda por cupom", list(cupom.values())),
        testar("Preço de tabela", [num(r["preco_tabela"]) for r in venda]),
        testar("Devoluções", [num(r["valor"]) for r in ler("fato_devolucao.csv")]),
        testar("Folha (salário e comissão)", [num(r[k]) for r in ler("fato_folha.csv") for k in ("salario", "comissao")]),
        testar("Lançamentos contábeis", [num(r["valor"]) for r in lanc]),
        testar("Contas a pagar: tudo", v(lambda r: True)),
        testar("Contas a pagar: sede", v(lambda r: r["centro_custo"] == "SEDE")),
        testar("Contas a pagar: lojas", v(lambda r: r["centro_custo"].startswith("L"))),
        testar("Contas a pagar: mercadoria", v(lambda r: r["centro_custo"] == "CD")),
        testar("Aprovador FIN-01", v(lambda r: r["aprovador"] == "FIN-01")),
        testar("Aprovador FIN-02", v(lambda r: r["aprovador"] == "FIN-02")),
    ]

    # duplicados: mesmo fornecedor, mesma nota, mesmo valor
    por_nf = defaultdict(list)
    for r in cp:
        por_nf[(r["id_fornecedor"], r["numero_nf"], r["valor"])].append(r)
    duplicados = [{"fornecedor": k[0], "categoria": forn[k[0]]["categoria"], "nf": k[1], "valor": num(k[2]),
                   "pagamentos": [r["data_pagamento"] for r in rs], "centro_custo": rs[0]["centro_custo"]}
                  for k, rs in por_nf.items() if len(rs) > 1]
    # mesmo valor repetido (contratos e contas recorrentes)
    valores = Counter(r["valor"] for r in cp)
    recorrentes = [{"valor": num(val), "vezes": c,
                    "natureza": Counter(r["natureza"] for r in cp if r["valor"] == val).most_common(1)[0][0]}
                   for val, c in valores.most_common(8)]
    # maior / segundo maior por fornecedor (RSF)
    por_forn = defaultdict(list)
    for r in cp:
        por_forn[r["id_fornecedor"]].append(num(r["valor"]))
    rsf = sorted(({"fornecedor": f, "categoria": forn[f]["categoria"], "notas": len(vs),
                   "maior": max(vs), "segundo": sorted(vs)[-2], "razao": round(max(vs) / sorted(vs)[-2], 1)}
                  for f, vs in por_forn.items() if len(vs) >= 5), key=lambda x: -x["razao"])[:6]
    # fornecedor com notas em sequência 1, 2, 3 e valores redondos
    sequencia = []
    for f, rs in defaultdict(list, {k: [r for r in cp if r["id_fornecedor"] == k] for k in por_forn}).items():
        nfs = sorted(int(r["numero_nf"]) for r in rs)
        if len(nfs) >= 4 and nfs == list(range(nfs[0], nfs[0] + len(nfs))):
            sequencia.append({"fornecedor": f, "razao_social": forn[f]["razao_social"], "cadastro": forn[f]["data_cadastro"],
                              "notas": len(nfs), "redondas": sum(1 for r in rs if num(r["valor"]) % 100 == 0),
                              "aprovadores": sorted({r["aprovador"] for r in rs}),
                              "total": round(sum(num(r["valor"]) for r in rs), 2)})
    # notas logo abaixo da alçada, por aprovador
    abaixo = Counter(r["aprovador"] for r in cp if 4_700 <= num(r["valor"]) < 5_000)
    perto = {a: sum(1 for r in cp if r["aprovador"] == a) for a in ("FIN-01", "FIN-02")}

    res = {"testes": {t["rotulo"]: t for t in testes}, "esperado_primeiro": {str(d): round(p, 4) for d, p in B1.items()},
           "esperado_dois": {str(d): round(p, 5) for d, p in BF2.items()},
           "duplicados": duplicados, "recorrentes": recorrentes, "rsf": rsf, "sequencia": sequencia,
           "abaixo_da_alcada": {a: {"notas_4700_a_4999": abaixo[a], "notas_total": perto[a]} for a in perto},
           "linhas": {"fato_conta_pagar": len(cp), "dim_fornecedor": len(forn), "fato_venda": len(venda),
                      "fato_lancamento": len(lanc)}}
    (AQUI / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nduplicados:", json.dumps(duplicados, ensure_ascii=False))
    print("recorrentes:", json.dumps(recorrentes[:5], ensure_ascii=False))
    print("rsf:", json.dumps(rsf[:3], ensure_ascii=False))
    print("sequencia:", json.dumps(sequencia, ensure_ascii=False))
    print("abaixo da alçada:", res["abaixo_da_alcada"])


if __name__ == "__main__":
    main()
