#!/usr/bin/env python3
"""
Episódio 4: caixa sobrando derruba a rentabilidade?

Testa, com as demonstrações anuais consolidadas (DFP) da CVM de 2015 a 2025, a ideia de
Perobelli, Famá e Sacramento (RCF, 2016): quem guarda liquidez contábil em excesso tem
retorno contábil (ROE) menor no ano seguinte. Usa o modelo Fleuriet, como o estudo:

- NCG (necessidade de capital de giro) = clientes (1.01.03) + estoques (1.01.04) - fornecedores (2.01.02)
- CCL (capital circulante líquido) = ativo circulante (1.01) - passivo circulante (2.01)
- ST (saldo de tesouraria) = CCL - NCG
- ROE = lucro líquido consolidado (3.11) / patrimônio líquido consolidado (2.03)

Cada companhia e ano: ST/ativo total (1) no fim do ano t contra o ROE do ano t+1.
Fica fora o setor financeiro (como no estudo) e quem tem PL zero ou negativo.
Diferenças do estudo: anual (não trimestral), medianas em vez de regressão, sem dados de mercado.

    python -I analise.py <pasta com dfp_AAAA.zip e cad_cia_aberta.csv>

Grava linhas.csv (código CVM, sem nome) e resultados.json (só agregados).
"""

import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

AQUI = Path(__file__).resolve().parent
ANOS = range(2015, 2026)
FINANCEIRO = ("BANC", "SEGURADORA", "SECURITIZ", "ARRENDAMENTO", "INTERMEDIA", "CRÉDITO IMOB", "BOLSAS", "SEM SETOR")
CONTAS = {"1": "at", "1.01": "ac", "1.01.03": "cli", "1.01.04": "est", "2.01": "pc", "2.01.02": "forn",
          "2.03": "pl", "3.11": "ll"}
TIPOS = [  # Fleuriet: sinais de CCL, NCG, ST
    ("I", "Excelente", 1, -1, 1), ("II", "Sólida", 1, 1, 1), ("III", "Insatisfatória", 1, 1, -1),
    ("IV", "Péssima", -1, 1, -1), ("V", "Muito ruim", -1, -1, -1), ("VI", "Alto risco", -1, -1, 1)]


def ler(z, nome):
    return csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="latin-1", newline=""), delimiter=";")


def setores(pasta):
    s = {}
    for r in sorted(csv.DictReader(open(pasta / "cad_cia_aberta.csv", encoding="latin-1", newline=""), delimiter=";"),
                    key=lambda r: r["DT_INI_CATEG"] or ""):
        if r["SETOR_ATIV"]:
            s[r["CD_CVM"].lstrip("0")] = r["SETOR_ATIV"]
    return s


def ano(pasta, a):
    """Contas do fim do ano a (consolidado, última versão entregue), por código CVM."""
    z = zipfile.ZipFile(pasta / f"dfp_{a}.zip")
    bruto = defaultdict(dict)  # (cd, versão) -> {campo: valor}
    for dem in ("BPA", "BPP", "DRE"):
        for r in ler(z, f"dfp_cia_aberta_{dem}_con_{a}.csv"):
            if r["DT_REFER"] != f"{a}-12-31" or not r["ORDEM_EXERC"].upper().startswith("Ú"):
                continue
            campo = CONTAS.get(r["CD_CONTA"])
            if campo:
                bruto[(r["CD_CVM"].lstrip("0"), int(r["VERSAO"]))][campo] = float(r["VL_CONTA"])
    final = {}
    for (cd, v), x in sorted(bruto.items()):
        final[cd] = x  # a versão mais alta fica por último
    return final


def sinal(x):
    return 1 if x > 0 else -1


def main():
    pasta = Path(sys.argv[1])
    setor = setores(pasta)
    dados = {a: ano(pasta, a) for a in ANOS}
    linhas, fora = [], Counter()
    for a in ANOS[:-1]:
        for cd, x in dados[a].items():
            if any(p in setor.get(cd, "").upper() for p in FINANCEIRO):
                fora["setor financeiro"] += 1; continue
            if any(k not in x for k in CONTAS.values()) or x["at"] <= 0:
                fora["falta conta no balanço"] += 1; continue
            y = dados[a + 1].get(cd)
            if not y or "ll" not in y or "pl" not in y:
                fora["sem DFP no ano seguinte"] += 1; continue
            if x["pl"] <= 0 or y["pl"] <= 0:
                fora["PL zero ou negativo"] += 1; continue
            ncg = x["cli"] + x["est"] - x["forn"]
            ccl = x["ac"] - x["pc"]
            st = ccl - ncg
            if ccl == 0 or ncg == 0 or st == 0:
                fora["CCL, NCG ou ST igual a zero"] += 1; continue
            tipo = next(t for t in TIPOS if (sinal(ccl), sinal(ncg), sinal(st)) == t[2:])
            linhas.append({"cd_cvm": cd, "ano": a, "ativo": x["at"], "ac": x["ac"], "pc": x["pc"], "clientes": x["cli"],
                           "estoques": x["est"], "fornecedores": x["forn"], "pl_t1": y["pl"], "ll_t1": y["ll"],
                           "ncg": ncg, "ccl": ccl, "st": st, "st_at": st / x["at"], "roe_t1": y["ll"] / y["pl"],
                           "tipo": tipo[0]})
    # quintos de ST/AT (todos os anos juntos)
    ordem = sorted(v["st_at"] for v in linhas)
    cortes = [ordem[int(len(ordem) * k / 5)] for k in (1, 2, 3, 4)]
    for v in linhas:
        v["quinto"] = 1 + sum(v["st_at"] >= c for c in cortes)
    res = {"n": len(linhas), "companhias": len({v["cd_cvm"] for v in linhas}), "fora": dict(fora),
           "cortes_st_at": cortes, "roe_mediana_geral": median(v["roe_t1"] for v in linhas),
           "prejuizo_geral": sum(v["roe_t1"] < 0 for v in linhas) / len(linhas), "quintos": {}, "tipos": {}, "anos": {}}
    for q in range(1, 6):
        s = [v for v in linhas if v["quinto"] == q]
        res["quintos"][q] = {"n": len(s), "st_at_mediana": median(v["st_at"] for v in s),
                             "roe_t1_mediana": median(v["roe_t1"] for v in s),
                             "prejuizo_t1": sum(v["roe_t1"] < 0 for v in s) / len(s)}
    for t in TIPOS:
        s = [v for v in linhas if v["tipo"] == t[0]]
        if s:
            res["tipos"][t[0]] = {"nome": t[1], "n": len(s), "parte": len(s) / len(linhas),
                                  "roe_t1_mediana": median(v["roe_t1"] for v in s),
                                  "prejuizo_t1": sum(v["roe_t1"] < 0 for v in s) / len(s)}
    for a in ANOS[:-1]:
        s = [v for v in linhas if v["ano"] == a]
        top = [v for v in s if v["quinto"] == 5]; base = [v for v in s if v["quinto"] == 3]
        res["anos"][a] = {"n": len(s), "roe_q5": median(v["roe_t1"] for v in top) if top else None,
                          "roe_q3": median(v["roe_t1"] for v in base) if base else None}
    campos = list(linhas[0])
    with open(AQUI / "linhas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, campos); w.writeheader(); w.writerows(linhas)
    (AQUI / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
