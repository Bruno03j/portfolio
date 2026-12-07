#!/usr/bin/env python3
"""
Orçamento de pessoal 2026 da Arvoredo Moda (rede fictícia, carteira assinada) contra o realizado.

    python -I arvoredo.py

O orçamento é montado como seria em dez/2025, só com o que se sabia então:
- quadro: quem estava ativo em 31/12/2025, em cada loja, nos 12 meses (vaga aberta é reposta);
- salários: salário base com o reajuste de 5% de 2026;
- comissões: meta de vendas de 2026 da loja x taxa de comissão da loja em 2025
  (comissão / vendas; a L10, aberta em jul/2025, usa jul a dez);
- encargos: 30% sobre salários e comissões (INSS, FGTS e provisões, como na DRE);
- benefícios: R$ 480 por pessoa por mês (vale-transporte e refeição).

O realizado vem dos lançamentos da DRE (contas 3.1 a 3.4) e é conferido, loja a loja e mês a
mês, contra a folha (fato_folha). Valores em centavos.
"""

import csv
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BASE = AQUI.parent.parent / "dados"
REAJUSTE, ENCARGOS_BP, BENEFICIO = 105, 3000, 480_00
CONTAS = {"3.1": "Salários", "3.2": "Comissões", "3.3": "Encargos", "3.4": "Benefícios"}
MESES = ["2026-%02d" % m for m in range(1, 13)]


def ler(nome):
    with open(BASE / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def c(s):
    """'1.234,56' ou '1234,56' -> centavos."""
    s = s.replace(".", "")
    neg = s.startswith("-")
    i, _, d = s.lstrip("-").partition(",")
    v = int(i or 0) * 100 + int((d + "00")[:2])
    return -v if neg else v


def pct(valor, bp):
    sinal = -1 if valor < 0 else 1
    return sinal * ((abs(valor) * bp + 5000) // 10000)


def fim_mes(comp):
    a, m = map(int, comp.split("-"))
    return date(a + (m == 12), m % 12 + 1, 1).toordinal() - 1


def calcular():
    vend = ler("dim_vendedor.csv")
    lojas = [r["id_loja"] for r in ler("dim_loja.csv")]
    lanc = ler("fato_lancamento.csv")
    folha = ler("fato_folha.csv")
    meta = ler("fato_meta.csv")
    corte = date(2025, 12, 31).isoformat()
    ativo = lambda v, d: v["data_admissao"] <= d and (not v["data_desligamento"] or v["data_desligamento"] > d)

    # ---------- orçamento
    quadro_orc = defaultdict(int)
    sal_orc = defaultdict(int)
    for v in vend:
        if ativo(v, corte):
            quadro_orc[v["id_loja"]] += 1
            sal_orc[v["id_loja"]] += c(v["salario_base"]) * REAJUSTE // 100
    vendas25, com25 = defaultdict(int), defaultdict(int)
    for r in lanc:
        if r["competencia"].startswith("2025") and r["codigo_conta"] in ("1.1", "3.2"):
            (vendas25 if r["codigo_conta"] == "1.1" else com25)[r["id_loja"]] += abs(c(r["valor"]))
    taxa = {lj: com25[lj] / vendas25[lj] for lj in lojas}
    meta26 = defaultdict(int)
    for r in meta:
        if r["competencia"].startswith("2026"):
            meta26[(r["id_loja"], r["competencia"])] += c(r["meta_valor"])
    orc = defaultdict(lambda: dict.fromkeys(CONTAS, 0))
    for lj in lojas:
        for m in MESES:
            o = orc[(lj, m)]
            o["3.1"] = sal_orc[lj]
            o["3.2"] = round(meta26[(lj, m)] * taxa[lj])
            o["3.3"] = pct(o["3.1"] + o["3.2"], ENCARGOS_BP)
            o["3.4"] = quadro_orc[lj] * BENEFICIO

    # ---------- realizado (DRE) e conferência com a folha
    real = defaultdict(lambda: dict.fromkeys(CONTAS, 0))
    for r in lanc:
        if r["competencia"].startswith("2026") and r["codigo_conta"] in CONTAS:
            real[(r["id_loja"], r["competencia"])][r["codigo_conta"]] += -c(r["valor"])
    fol = defaultdict(lambda: [0, 0, 0.0])
    for r in folha:
        if r["competencia"].startswith("2026"):
            f = fol[(r["id_loja"], r["competencia"])]
            f[0] += c(r["salario"])
            f[1] += c(r["comissao"])
            dias_mes = fim_mes(r["competencia"]) - date(*map(int, (r["competencia"] + "-01").split("-"))).toordinal() + 1
            f[2] += int(r["dias_ativos"]) / dias_mes
    for k in set(real) | set(fol):
        assert real[k]["3.1"] == fol[k][0] and real[k]["3.2"] == fol[k][1], ("DRE x folha", k)

    # ---------- quadro, admissões, desligamentos e turnover de 2026
    mov = []
    for m in MESES:
        ini, fim = m + "-01", date.fromordinal(fim_mes(m)).isoformat()
        for lj in lojas:
            eq = [v for v in vend if v["id_loja"] == lj]
            mov.append({"mes": m, "loja": lj, "quadro": sum(ativo(v, fim) for v in eq),
                        "admissoes": sum(ini <= v["data_admissao"] <= fim for v in eq),
                        "desligamentos": sum(bool(v["data_desligamento"]) and ini <= v["data_desligamento"] <= fim for v in eq),
                        "pessoas_mes_orc": quadro_orc[lj], "pessoas_mes_real": round(fol[(lj, m)][2], 4)})

    tot = lambda d, conta=None: sum(v[conta] if conta else sum(v.values()) for v in d.values())
    adm = sum(x["admissoes"] for x in mov)
    desl = sum(x["desligamentos"] for x in mov)
    quadro_ini = sum(quadro_orc.values())
    quadro_medio = sum(x["quadro"] for x in mov) / 12
    res = {
        "lojas": lojas, "meses": MESES, "contas": CONTAS,
        "orcado": {"%s|%s" % k: v for k, v in sorted(orc.items())},
        "realizado": {"%s|%s" % k: v for k, v in sorted(real.items())},
        "movimento": mov,
        "taxa_comissao": {lj: round(t, 6) for lj, t in taxa.items()},
        "nomes_loja": [[r["id_loja"], r["nome"]] for r in ler("dim_loja.csv")],
        "meta": {lj: sum(v for (l, _), v in meta26.items() if l == lj) for lj in lojas},
        "vendas": {lj: sum(abs(c(r["valor"])) for r in lanc if r["id_loja"] == lj and r["competencia"].startswith("2026")
                           and r["codigo_conta"] == "1.1") for lj in lojas},
        "resumo": {
            "orcado": tot(orc), "realizado": tot(real),
            "por_conta": {k: [tot(orc, k), tot(real, k)] for k in CONTAS},
            "quadro_dez25": quadro_ini, "quadro_dez26": sum(x["quadro"] for x in mov if x["mes"] == "2026-12"),
            "quadro_medio": round(quadro_medio, 2), "admissoes": adm, "desligamentos": desl,
            "turnover": round((adm + desl) / 2 / quadro_medio, 6),
            "pessoas_mes_orc": quadro_ini * 12, "pessoas_mes_real": round(sum(x["pessoas_mes_real"] for x in mov), 2),
            "meta26": sum(meta26.values()),
            "vendas26": sum(abs(c(r["valor"])) for r in lanc if r["competencia"].startswith("2026") and r["codigo_conta"] == "1.1"),
        },
    }
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    r = calcular()["resumo"]
    br = lambda v: "R$ {:,.0f}".format(v / 100).replace(",", ".")
    print("orçado", br(r["orcado"]), "realizado", br(r["realizado"]), "dif", br(r["realizado"] - r["orcado"]),
          "%+.1f%%" % (100 * (r["realizado"] / r["orcado"] - 1)))
    for k, (o, re) in r["por_conta"].items():
        print(" ", k, CONTAS[k], br(o), br(re), "%+.1f%%" % (100 * (re / o - 1)))
    print("quadro dez25", r["quadro_dez25"], "dez26", r["quadro_dez26"], "médio", r["quadro_medio"], "adm", r["admissoes"],
          "desl", r["desligamentos"], "turnover %.1f%%" % (100 * r["turnover"]))
    print("pessoas-mês orç", r["pessoas_mes_orc"], "real", r["pessoas_mes_real"], "meta", br(r["meta26"]), "vendas", br(r["vendas26"]))
