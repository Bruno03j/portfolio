#!/usr/bin/env python3
"""
Episódio 2: quem tem má notícia entrega o balanço mais tarde?

Replica, com as demonstrações anuais (DFP) de 2016 a 2025, a pergunta de
Vivas, Ferreira e Costa (RAE, 2020), que usaram 2010 a 2016:

- data esperada = mesmo dia da semana da entrega do ano anterior (entrega anterior + 364 dias);
- postergou = entregou depois da data esperada;
- boa notícia = lucro líquido do ano maior que o do ano anterior (o comparativo da própria DFP);
- prazo legal = 3 meses do fim do exercício (Resolução CVM 80, art. 30, II, a; antes, Instrução CVM 480,
  art. 28, II, a): até 31/03. Exceção: o balanço de 2019 teve 2 meses a mais pela pandemia
  (Deliberação CVM 849/2020, item III): até 31/05/2020.

Data de entrega = DT_RECEB da versão 1 (a entrega original, antes de qualquer reapresentação).
Fica fora o setor financeiro (bancos, seguros, securitização, arrendamento, intermediação), como no estudo.

    python -I analise.py <pasta com dfp_AAAA.zip e cad_cia_aberta.csv>

Grava resultados.json (só agregados) e linhas.csv (uma linha por companhia e ano, com o
código CVM e sem nome), que alimenta a planilha.
"""

import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import median

AQUI = Path(__file__).resolve().parent
ANOS = range(2016, 2026)
PRAZO = {a: date(a + 1, 3, 31) for a in ANOS} | {2019: date(2020, 5, 31)}
FINANCEIRO = ("BANC", "SEGURADORA", "SECURITIZ", "ARRENDAMENTO", "INTERMEDIA")


def ler(z, nome):
    return csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="latin-1", newline=""), delimiter=";")


def setores(pasta):
    """CD_CVM -> setor de atividade (o cadastro repete a companhia; fica o setor não vazio mais recente)."""
    s = {}
    for r in sorted(csv.DictReader(open(pasta / "cad_cia_aberta.csv", encoding="latin-1", newline=""), delimiter=";"),
                    key=lambda r: r["DT_INI_CATEG"] or ""):
        if r["SETOR_ATIV"]:
            s[r["CD_CVM"].lstrip("0")] = r["SETOR_ATIV"]
    return s


def ano(pasta, a):
    """Entregas (versão 1) e lucro líquido do ano e do comparativo, por código CVM."""
    z = zipfile.ZipFile(pasta / f"dfp_{a}.zip")
    entrega = {}
    for r in ler(z, f"dfp_cia_aberta_{a}.csv"):
        if r["DT_REFER"] == f"{a}-12-31" and r["VERSAO"] == "1":
            entrega[r["CD_CVM"].lstrip("0")] = date.fromisoformat(r["DT_RECEB"])
    lucro = {}  # cd -> (versão, lucro do ano, lucro do ano anterior); consolidado vence individual
    for tipo in ("ind", "con"):
        bruto = defaultdict(dict)
        for r in ler(z, f"dfp_cia_aberta_DRE_{tipo}_{a}.csv"):
            if r["DT_REFER"] != f"{a}-12-31" or r["CD_CONTA"] != "3.11":
                continue
            ordem = "ultimo" if r["ORDEM_EXERC"].upper().startswith("Ú") else "penultimo"
            bruto[(r["CD_CVM"].lstrip("0"), int(r["VERSAO"]))][ordem] = float(r["VL_CONTA"])
        menor = {}
        for (cd, v), x in bruto.items():
            if "ultimo" in x and "penultimo" in x and (cd not in menor or v < menor[cd][0]):
                menor[cd] = (v, x["ultimo"], x["penultimo"])
        lucro.update(menor)
    return entrega, lucro


def percentil(v, p):
    """Igual ao PERCENTIL.INC do Excel (interpolação linear)."""
    v = sorted(v)
    k = (len(v) - 1) * p
    i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


def resumo(linhas, chave):
    """% que postergou, média de dias contra a data esperada e % depois do prazo legal, por grupo."""
    out = {}
    for g in (True, False):
        sel = [x for x in linhas if x[chave] == g]
        if not sel:
            continue
        out["sim" if g else "nao"] = {
            "n": len(sel),
            "postergou": sum(x["postergou"] for x in sel) / len(sel),
            "dias_vs_esperada_media": sum(x["dias_vs_esperada"] for x in sel) / len(sel),
            "dias_vs_esperada_media_w": sum(x["dias_w"] for x in sel) / len(sel),
            "dias_vs_esperada_mediana": median(x["dias_vs_esperada"] for x in sel),
            "dias_ate_entrega_mediana": median(x["dias_ate_entrega"] for x in sel),
            "apos_prazo": sum(x["apos_prazo"] for x in sel) / len(sel),
        }
    return out


def main():
    pasta = Path(sys.argv[1])
    setor = setores(pasta)
    dados = {a: ano(pasta, a) for a in [ANOS[0] - 1, *ANOS]}
    linhas, fora, avisos = [], Counter(), Counter()
    for a in ANOS:
        entrega, lucro = dados[a]
        anterior = dados[a - 1][0]
        for cd, dt in entrega.items():
            if any(p in setor.get(cd, "").upper() for p in FINANCEIRO):
                fora["setor financeiro"] += 1
                continue
            if cd not in lucro:
                fora["sem lucro líquido (3.11) do ano e do comparativo"] += 1
                continue
            if cd not in anterior:
                fora["sem entrega no ano anterior"] += 1
                continue
            v, lu, lp = lucro[cd]
            if v > 1:
                avisos["lucro lido da versão reapresentada (a CVM só guarda a DRE da última versão)"] += 1
            esperada = anterior[cd] + timedelta(days=364)
            linhas.append({
                "ano": a, "cd_cvm": cd, "entrega": dt.isoformat(), "entrega_anterior": anterior[cd].isoformat(),
                "lucro": lu, "lucro_anterior": lp,
                "dias_vs_esperada": (dt - esperada).days, "postergou": dt > esperada,
                "boa_noticia": lu > lp, "prejuizo": lu < 0,
                "dias_ate_entrega": (dt - date(a, 12, 31)).days, "apos_prazo": dt > PRAZO[a],
            })
    # como no estudo: dias contra a data esperada aparados em 1% e 99% (no conjunto de todos os anos)
    p1, p99 = percentil([x["dias_vs_esperada"] for x in linhas], .01), percentil([x["dias_vs_esperada"] for x in linhas], .99)
    for x in linhas:
        x["dias_w"] = min(max(x["dias_vs_esperada"], p1), p99)
    por_ano = {}
    for a in ANOS:
        la = [x for x in linhas if x["ano"] == a]
        por_ano[a] = {"n": len(la), "noticia": resumo(la, "boa_noticia"), "resultado": resumo(la, "prejuizo")}
    anos_ma_dias_mais = sum(r["noticia"]["nao"]["dias_vs_esperada_media_w"] > r["noticia"]["sim"]["dias_vs_esperada_media_w"] for r in por_ano.values())
    sem_pandemia = [x for x in linhas if x["ano"] not in (2019, 2020)]
    anos_ma_posterga_mais = sum(r["noticia"]["nao"]["postergou"] > r["noticia"]["sim"]["postergou"] for r in por_ano.values())
    anos_prejuizo_atrasa_mais = sum(r["resultado"]["sim"]["apos_prazo"] > r["resultado"]["nao"]["apos_prazo"] for r in por_ano.values())
    res = {
        "fonte": "CVM, dados abertos: DFP de companhias abertas (dfp_cia_aberta_AAAA.zip) e cadastro (cad_cia_aberta.csv)",
        "anos": [ANOS[0], ANOS[-1]], "observacoes": len(linhas), "companhias": len({x["cd_cvm"] for x in linhas}),
        "fora": dict(fora), "avisos": dict(avisos), "corte_1_99": [p1, p99],
        "noticia": resumo(linhas, "boa_noticia"), "resultado": resumo(linhas, "prejuizo"),
        "por_ano": por_ano, "anos_ma_posterga_mais": anos_ma_posterga_mais,
        "anos_prejuizo_atrasa_mais": anos_prejuizo_atrasa_mais, "anos_ma_dias_mais": anos_ma_dias_mais,
        "sem_2019_2020": {"n": len(sem_pandemia), "noticia": resumo(sem_pandemia, "boa_noticia"),
                          "resultado": resumo(sem_pandemia, "prejuizo")},
        "prazo": {a: d.isoformat() for a, d in PRAZO.items()},
    }
    (AQUI / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    with open(AQUI / "linhas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ano", "cd_cvm", "entrega", "entrega_anterior", "lucro", "lucro_anterior"])
        for x in linhas:
            w.writerow([x["ano"], x["cd_cvm"], x["entrega"], x["entrega_anterior"], x["lucro"], x["lucro_anterior"]])
    print(json.dumps({k: res[k] for k in ("observacoes", "companhias", "fora", "avisos", "corte_1_99", "noticia", "resultado",
                                           "anos_ma_posterga_mais", "anos_prejuizo_atrasa_mais", "anos_ma_dias_mais")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
