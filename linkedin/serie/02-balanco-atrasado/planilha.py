#!/usr/bin/env python3
"""
Grava balanco_atrasado_2016_2025.xlsx só com fórmulas, a partir de linhas.csv (gerado por analise.py).

    python -I planilha.py             grava a planilha
    python -I planilha.py --conferir  lê os valores que o Excel calculou e compara com resultados.json

Nenhuma conta do resumo sai do Python: o Excel calcula tudo a partir das datas de entrega e do lucro.
Sem nome de companhia: só o código CVM, que qualquer pessoa consulta no site da CVM.
"""

import csv
import json
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.formula import ArrayFormula

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "balanco_atrasado_2016_2025.xlsx"
ANOS = list(range(2016, 2026))
AZUL = PatternFill("solid", fgColor="1240E0")
GRUPOS = [  # rótulo, coluna da marca, valor, chave no resultados.json
    ("Boa notícia (lucro maior que no ano anterior)", "L", 1, ("noticia", "sim")),
    ("Má notícia (lucro igual ou menor)", "L", 0, ("noticia", "nao")),
    ("Com prejuízo no ano", "M", 1, ("resultado", "sim")),
    ("Sem prejuízo no ano", "M", 0, ("resultado", "nao")),
]


def cabecalho(ws, nomes, larguras):
    for i, (n, w) in enumerate(zip(nomes, larguras), 1):
        c = ws.cell(1, i, n)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), AZUL
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[c.column_letter].width = w
    ws.freeze_panes = "A2"


def gravar():
    linhas = list(csv.DictReader(open(AQUI / "linhas.csv", encoding="utf-8")))
    n = len(linhas) + 1
    wb = Workbook()
    leia = wb.active
    leia.title = "Leia-me"
    for i, t in enumerate([
        "Quem tem má notícia entrega o balanço mais tarde? Companhias abertas, DFP de 2016 a 2025",
        "",
        "Fonte: CVM, dados abertos (dados.cvm.gov.br): dfp_cia_aberta_AAAA.zip e cad_cia_aberta.csv.",
        "Uma linha por companhia e ano. Fica fora o setor financeiro (bancos, seguros, securitização, arrendamento, intermediação).",
        "Entrega = data de recebimento da versão 1 da DFP na CVM (a entrega original, antes de reapresentação).",
        "Lucro = conta 3.11 da DRE (consolidada quando existe), na escala da própria DFP; só se compara com o ano anterior da mesma linha.",
        "",
        "Aba Dados: as colunas G a O são fórmulas. Data esperada = entrega do ano anterior + 364 dias (mesmo dia da semana).",
        "Prazo legal: 3 meses do fim do exercício (31/03); balanço de 2019: 31/05/2020 (Deliberação CVM 849/2020).",
        "Aba Resumo: COUNTIFS, AVERAGEIFS, PERCENTIL e MED com SE. Os dias contra a data esperada são aparados em 1% e 99%, como no estudo.",
        "Aba Por ano: os mesmos números, ano a ano.",
        "",
        "Estudo replicado: Vivas, Ferreira e Costa (2020), RAE 60(5), DOI 10.1590/S0034-759020200505.",
    ], 1):
        leia.cell(i, 1, t).font = Font(bold=(i == 1), size=14 if i == 1 else 11)
    leia.column_dimensions["A"].width = 130

    ws = wb.create_sheet("Dados")
    cabecalho(ws, ["Ano do balanço", "Código CVM", "Entrega", "Entrega do ano anterior", "Lucro do ano", "Lucro do ano anterior",
                   "Prazo legal", "Data esperada", "Dias contra a esperada", "Dias aparados (1% a 99%)", "Postergou (1 = sim)",
                   "Boa notícia (1 = sim)", "Prejuízo (1 = sim)", "Depois do prazo (1 = sim)", "Dias do fim do ano até a entrega"],
              [10, 11, 12, 12, 16, 16, 12, 12, 11, 12, 11, 11, 11, 11, 13])
    for r, x in enumerate(linhas, 2):
        ws.cell(r, 1, int(x["ano"]))
        ws.cell(r, 2, x["cd_cvm"])
        ws.cell(r, 3, date.fromisoformat(x["entrega"])).number_format = "dd/mm/yyyy"
        ws.cell(r, 4, date.fromisoformat(x["entrega_anterior"])).number_format = "dd/mm/yyyy"
        ws.cell(r, 5, float(x["lucro"])).number_format = "#,##0"
        ws.cell(r, 6, float(x["lucro_anterior"])).number_format = "#,##0"
        ws.cell(r, 7, f"=IF(A{r}=2019,DATE(2020,5,31),DATE(A{r}+1,3,31))").number_format = "dd/mm/yyyy"
        ws.cell(r, 8, f"=D{r}+364").number_format = "dd/mm/yyyy"
        ws.cell(r, 9, f"=C{r}-H{r}")
        ws.cell(r, 10, f"=MIN(MAX(I{r},Resumo!$B$3),Resumo!$B$4)")
        ws.cell(r, 11, f"=IF(C{r}>H{r},1,0)")
        ws.cell(r, 12, f"=IF(E{r}>F{r},1,0)")
        ws.cell(r, 13, f"=IF(E{r}<0,1,0)")
        ws.cell(r, 14, f"=IF(C{r}>G{r},1,0)")
        ws.cell(r, 15, f"=C{r}-DATE(A{r},12,31)")

    rs = wb.create_sheet("Resumo")
    rs["A1"] = "Resumo de 2016 a 2025"
    rs["A1"].font = Font(bold=True, size=14)
    rs["A3"], rs["B3"] = "Corte de 1% (dias)", f"=_xlfn.PERCENTILE.INC(Dados!$I$2:$I${n},0.01)"
    rs["A4"], rs["B4"] = "Corte de 99% (dias)", f"=_xlfn.PERCENTILE.INC(Dados!$I$2:$I${n},0.99)"
    nomes = ["Grupo", "Balanços", "Postergou (%)", "Dias contra a esperada (média aparada)", "Depois do prazo legal (%)",
             "Dias até a entrega (mediana)"]
    for i, t in enumerate(nomes, 1):
        c = rs.cell(6, i, t)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), AZUL
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for k, w in zip("ABCDEF", (46, 11, 13, 20, 15, 15)):
        rs.column_dimensions[k].width = w
    for i, (rot, col, v, _) in enumerate(GRUPOS):
        r = 7 + i
        faixa = f"Dados!${col}$2:${col}${n}"
        rs.cell(r, 1, rot)
        rs.cell(r, 2, f"=COUNTIFS({faixa},{v})")
        rs.cell(r, 3, f"=AVERAGEIFS(Dados!$K$2:$K${n},{faixa},{v})").number_format = "0.0%"
        rs.cell(r, 4, f"=AVERAGEIFS(Dados!$J$2:$J${n},{faixa},{v})").number_format = "0.00"
        rs.cell(r, 5, f"=AVERAGEIFS(Dados!$N$2:$N${n},{faixa},{v})").number_format = "0.0%"
        rs[f"F{r}"] = ArrayFormula(f"F{r}", f"=MEDIAN(IF({faixa}={v},Dados!$O$2:$O${n}))")
    rs["A12"] = "Diferença em dias (má menos boa notícia)"
    rs["D12"] = "=D8-D7"
    rs["D12"].number_format = "0.00"
    rs["A13"] = "Quantas vezes o prejuízo passa do prazo (com ÷ sem)"
    rs["E13"] = "=E9/E10"
    rs["E13"].number_format = "0.0"

    pa = wb.create_sheet("Por ano")
    cab = ["Ano", "Balanços", "Depois do prazo: com prejuízo", "Depois do prazo: sem prejuízo",
           "Dias contra a esperada: má notícia", "Dias contra a esperada: boa notícia"]
    for i, t in enumerate(cab, 1):
        c = pa.cell(1, i, t)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), AZUL
        c.alignment = Alignment(wrap_text=True, vertical="top")
        pa.column_dimensions[c.column_letter].width = 16
    A = f"Dados!$A$2:$A${n}"
    for i, a in enumerate(ANOS, 2):
        pa.cell(i, 1, a)
        pa.cell(i, 2, f"=COUNTIFS({A},A{i})")
        pa.cell(i, 3, f"=AVERAGEIFS(Dados!$N$2:$N${n},{A},A{i},Dados!$M$2:$M${n},1)").number_format = "0.0%"
        pa.cell(i, 4, f"=AVERAGEIFS(Dados!$N$2:$N${n},{A},A{i},Dados!$M$2:$M${n},0)").number_format = "0.0%"
        pa.cell(i, 5, f"=AVERAGEIFS(Dados!$J$2:$J${n},{A},A{i},Dados!$L$2:$L${n},0)").number_format = "0.00"
        pa.cell(i, 6, f"=AVERAGEIFS(Dados!$J$2:$J${n},{A},A{i},Dados!$L$2:$L${n},1)").number_format = "0.00"
    pa.cell(13, 1, "Anos em que o prejuízo passou mais do prazo")
    pa.cell(13, 3, "=SUMPRODUCT(--(C2:C11>D2:D11))")
    pa.cell(14, 1, "Anos em que a má notícia saiu mais tarde")
    pa.cell(14, 5, "=SUMPRODUCT(--(E2:E11>F2:F11))")
    wb.save(SAIDA)
    print("gravado:", SAIDA.name, len(linhas), "linhas")


def conferir():
    R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
    wb = load_workbook(SAIDA, data_only=True)
    rs, pa = wb["Resumo"], wb["Por ano"]
    ok = 0
    assert abs(rs["B3"].value - R["corte_1_99"][0]) < 1e-6 and abs(rs["B4"].value - R["corte_1_99"][1]) < 1e-6, "corte"
    for i, (rot, _, _, (g, k)) in enumerate(GRUPOS):
        r, x = 7 + i, R[g][k]
        for col, chave in (("B", "n"), ("C", "postergou"), ("D", "dias_vs_esperada_media_w"), ("E", "apos_prazo"),
                           ("F", "dias_ate_entrega_mediana")):
            v = rs[f"{col}{r}"].value
            assert v is not None and abs(v - x[chave]) < 1e-9, f"{rot} {chave}: Excel {v} x Python {x[chave]}"
            ok += 1
    for i, a in enumerate(ANOS, 2):
        y = R["por_ano"][str(a)]
        for col, (g, k, chave) in (("C", ("resultado", "sim", "apos_prazo")), ("D", ("resultado", "nao", "apos_prazo")),
                                   ("E", ("noticia", "nao", "dias_vs_esperada_media_w")), ("F", ("noticia", "sim", "dias_vs_esperada_media_w"))):
            assert abs(pa[f"{col}{i}"].value - y[g][k][chave]) < 1e-9, f"{a} {col}"
            ok += 1
    assert pa["C13"].value == R["anos_prejuizo_atrasa_mais"] and pa["E14"].value == R["anos_ma_dias_mais"]
    ok += 2
    print(f"Excel = Python: {ok} conferências")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    conferir() if "--conferir" in sys.argv else gravar()
