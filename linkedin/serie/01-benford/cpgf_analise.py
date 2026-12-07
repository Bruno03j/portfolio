"""
Lei de Benford no Cartão de Pagamento do Governo Federal (CPGF).

Dados: Portal da Transparência, download mensal
  https://portaldatransparencia.gov.br/download-de-dados/cpgf/AAAAMM
(CSV em latin-1, separado por ;). Uso:
  python -I cpgf_analise.py <pasta com os AAAAMM_CPGF.csv>

Grava cpgf_resultados.json só com números agregados: nenhum nome de
portador ou de fornecedor sai deste script.
"""

import csv
import glob
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
B1 = {d: math.log10(1 + 1 / d) for d in range(1, 10)}
BF2 = {d: math.log10(1 + 1 / d) for d in range(10, 100)}
LIMITE_2026 = 3_274.61  # pequeno vulto, compras e serviços, CPGF (tabela da UFMG, jun/2026)


def num(s):
    return float(s.replace(".", "").replace(",", "."))


def dois(v):
    s = "%.10e" % abs(v)
    return int(s[0] + s[2])


def faixa(m, lim):
    return ("próxima", "aceitável", "marginal", "fora")[sum(m > x for x in lim)]


def teste(vals):
    vals = [v for v in vals if v >= 10]
    n = len(vals)
    f2 = Counter(dois(v) for v in vals)
    d1 = Counter(k // 10 for k in f2.elements())
    o1 = {d: d1[d] / n for d in B1}
    of2 = {d: f2[d] / n for d in BF2}
    mad1 = sum(abs(o1[d] - B1[d]) for d in B1) / 9
    madf2 = sum(abs(of2[d] - BF2[d]) for d in BF2) / 90
    z = lambda o, p: (abs(o - p) - 1 / (2 * n)) / math.sqrt(p * (1 - p) / n)
    picos = sorted(({"digitos": d, "obs": f2[d], "esp": round(n * BF2[d]), "z": round(z(of2[d], BF2[d]), 1)}
                    for d in BF2 if of2[d] > BF2[d] and z(of2[d], BF2[d]) > 1.96), key=lambda p: -p["z"])
    return {"n": n, "primeiro": {str(d): round(o1[d], 4) for d in B1}, "mad1": round(mad1, 4),
            "faixa1": faixa(mad1, (0.006, 0.012, 0.015)), "dois": {str(d): round(of2[d], 5) for d in BF2},
            "madf2": round(madf2, 5), "faixaf2": faixa(madf2, (0.0012, 0.0018, 0.0022)), "picos": picos[:10],
            "ordens": round(math.log10(max(vals) / min(vals)), 1)}


def main():
    pasta = Path(sys.argv[1])
    linhas = []
    for arq in sorted(glob.glob(str(pasta / "*_CPGF.csv"))):
        with open(arq, encoding="latin-1", newline="") as f:
            for r in csv.DictReader(f, delimiter=";"):
                linhas.append(r)
    tipos = Counter()
    valor_tipo = defaultdict(float)
    compras, saques = [], []
    for r in linhas:
        t, v = r["TRANSAÇÃO"], num(r["VALOR TRANSAÇÃO"])
        tipos[t] += 1
        valor_tipo[t] += v
        if t.startswith("COMPRA"):
            compras.append(r)
        elif t.startswith("SAQUE"):
            saques.append(r)

    def data(r):
        d = r["DATA TRANSAÇÃO"]
        if not d or "/" not in d:
            return None
        dd, mm, aa = d.split("/")
        return date(int(aa), int(mm), int(dd))

    v_compra = [num(r["VALOR TRANSAÇÃO"]) for r in compras if num(r["VALOR TRANSAÇÃO"]) > 0]
    v_saque = [num(r["VALOR TRANSAÇÃO"]) for r in saques if num(r["VALOR TRANSAÇÃO"]) > 0]
    c26 = [r for r in compras if data(r) and data(r).year == 2026 and num(r["VALOR TRANSAÇÃO"]) > 0]
    v26 = [num(r["VALOR TRANSAÇÃO"]) for r in c26]

    # perto do limite de 2026: faixas de R$ 100 entre R$ 2.500 e R$ 4.000
    faixas = Counter(int(v // 100) * 100 for v in v26 if 2_500 <= v < 4_000)
    logo_abaixo = sum(1 for v in v26 if LIMITE_2026 - 200 < v <= LIMITE_2026)
    logo_acima = sum(1 for v in v26 if LIMITE_2026 < v <= LIMITE_2026 + 200)

    # mesmo portador, mesmo fornecedor, mesmo dia, várias compras que somadas passam do limite
    grupos = defaultdict(list)
    for r in c26:
        grupos[(r["CPF PORTADOR"], r["NOME PORTADOR"], r["CNPJ OU CPF FAVORECIDO"], r["DATA TRANSAÇÃO"])].append(
            num(r["VALOR TRANSAÇÃO"]))
    fracion = [vs for vs in grupos.values() if len(vs) > 1 and sum(vs) > LIMITE_2026 and max(vs) <= LIMITE_2026]
    # mesma compra repetida: portador, fornecedor, dia e valor iguais
    repet = Counter((r["CPF PORTADOR"], r["NOME PORTADOR"], r["CNPJ OU CPF FAVORECIDO"], r["DATA TRANSAÇÃO"],
                     r["VALOR TRANSAÇÃO"]) for r in compras)
    repetidas = sum(c - 1 for c in repet.values() if c > 1)
    redondo_saque = sum(1 for v in v_saque if v % 10 == 0) / len(v_saque) if v_saque else 0
    redondo_compra = sum(1 for v in v_compra if v % 10 == 0) / len(v_compra)

    res = {
        "fonte": "Portal da Transparência, CPGF, extratos de jan/2025 a out/2026",
        "linhas": len(linhas),
        "meses": sorted({r["ANO EXTRATO"] + "-" + r["MÊS EXTRATO"] for r in linhas}),
        "tipos": [{"tipo": t, "linhas": c, "valor": round(valor_tipo[t], 2)} for t, c in tipos.most_common()],
        "orgaos": len({r["CÓDIGO ÓRGÃO"] for r in linhas}),
        "unidades": len({r["CÓDIGO UNIDADE GESTORA"] for r in linhas}),
        "compras": teste(v_compra),
        "saques": teste(v_saque) if len(v_saque) > 100 else None,
        "compras_2026": teste(v26),
        "limite_2026": LIMITE_2026,
        "perto_do_limite": {"faixas_100": {str(k): faixas[k] for k in sorted(faixas)},
                            "200_abaixo": logo_abaixo, "200_acima": logo_acima,
                            "acima_do_limite": sum(1 for v in v26 if v > LIMITE_2026), "compras_2026": len(v26)},
        "mesmo_dia_mesmo_fornecedor_passa_limite": {"casos": len(fracion), "compras": sum(len(v) for v in fracion),
                                                    "valor": round(sum(sum(v) for v in fracion), 2)},
        "compras_repetidas": repetidas,
        "pct_redondo": {"saque": round(100 * redondo_saque, 1), "compra": round(100 * redondo_compra, 1)},
    }
    (AQUI / "cpgf_resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("compras", "saques", "compras_2026")}, ensure_ascii=False, indent=1))
    for k in ("compras", "saques", "compras_2026"):
        t = res[k]
        if t:
            print(k, "n=%d ordens=%.1f MAD1=%.4f (%s) MADF2=%.5f (%s)" % (t["n"], t["ordens"], t["mad1"], t["faixa1"], t["madf2"], t["faixaf2"]))
            print("   1º:", t["primeiro"])
            print("   picos:", [(p["digitos"], p["z"], p["obs"], p["esp"]) for p in t["picos"][:8]])


if __name__ == "__main__":
    main()
