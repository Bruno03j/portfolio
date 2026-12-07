"""
Planilha para conferir o estudo sem Python: as compras de 2026 do CPGF e as
contas da Lei de Benford feitas só com fórmulas do Excel.

Uso: python -I cpgf_planilha.py <pasta com os AAAAMM_CPGF.csv>
Grava cpgf_benford_2026.xlsx. Não leva nome nem CPF de portador.
"""

import csv
import glob
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

AQUI = Path(__file__).resolve().parent
LIMITE = 3274.61
AZUL = PatternFill("solid", fgColor="1240E0")
BRANCO = Font(color="FFFFFF", bold=True)


def num(s):
    return float(s.replace(".", "").replace(",", "."))


def cabecalho(ws, nomes, larguras):
    for i, (n, w) in enumerate(zip(nomes, larguras), 1):
        c = ws.cell(row=1, column=i, value=n)
        c.fill, c.font = AZUL, BRANCO
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def main():
    linhas = []
    for arq in sorted(glob.glob(str(Path(sys.argv[1]) / "*_CPGF.csv"))):
        with open(arq, encoding="latin-1", newline="") as f:
            for r in csv.DictReader(f, delimiter=";"):
                if not r["TRANSAÇÃO"].startswith("COMPRA") or "/" not in r["DATA TRANSAÇÃO"]:
                    continue
                dd, mm, aa = map(int, r["DATA TRANSAÇÃO"].split("/"))
                v = num(r["VALOR TRANSAÇÃO"])
                if aa == 2026 and v > 0:
                    linhas.append((date(aa, mm, dd), r["NOME ÓRGÃO SUPERIOR"], r["TRANSAÇÃO"], v))
    linhas.sort()
    n = len(linhas) + 1

    wb = Workbook()
    leia = wb.active
    leia.title = "Leia-me"
    texto = [
        "Lei de Benford nas compras com o Cartão de Pagamento do Governo Federal (CPGF), 2026",
        "",
        "Fonte: Portal da Transparência, download mensal em https://portaldatransparencia.gov.br/download-de-dados/cpgf",
        "Extratos de jan a out/2026, só transações de compra com data em 2026. Saques e linhas sob sigilo ficam de fora.",
        "Nome e CPF de portador foram retirados. Ficam data, órgão superior, tipo e valor.",
        "",
        "Aba Dados: uma linha por compra. As colunas E e F calculam o primeiro e os dois primeiros dígitos com fórmula.",
        "Aba Benford: conta quantas compras começam com cada dígito e compara com log10(1 + 1/d).",
        "Aba Limite: compras por faixa de R$ 100 perto do limite de pequeno vulto (R$ %s em 2026)." % f"{LIMITE:.2f}".replace(".", ","),
        "",
        "Desvio médio absoluto (MAD), critério de Nigrini (2012) para o primeiro dígito:",
        "até 0,006 conformidade próxima; até 0,012 aceitável; até 0,015 marginal; acima disso, fora da lei.",
        "Limite de pequeno vulto: tabela da UFMG (Portaria MF 1.344/2023), atualizada em jun/2026.",
    ]
    for i, t in enumerate(texto, 1):
        leia.cell(row=i, column=1, value=t)
    leia["A1"].font = Font(bold=True, size=14)
    leia.column_dimensions["A"].width = 120

    dados = wb.create_sheet("Dados")
    cabecalho(dados, ["Data", "Órgão superior", "Transação", "Valor (R$)", "1º dígito", "2 primeiros dígitos"],
              [12, 48, 28, 14, 11, 19])
    for i, (d, org, tr, v) in enumerate(linhas, 2):
        dados.cell(row=i, column=1, value=d).number_format = "dd/mm/yyyy"
        dados.cell(row=i, column=2, value=org)
        dados.cell(row=i, column=3, value=tr)
        dados.cell(row=i, column=4, value=v).number_format = "#,##0.00"
        dados.cell(row=i, column=5, value=f'=IF(D{i}>=10,VALUE(LEFT(INT(D{i}),1)),"")')
        dados.cell(row=i, column=6, value=f'=IF(D{i}>=10,VALUE(LEFT(INT(D{i}),2)),"")')

    b = wb.create_sheet("Benford")
    cabecalho(b, ["Dígito", "Compras", "% observado", "% esperado (Benford)", "Diferença absoluta"], [10, 12, 15, 22, 20])
    for d in range(1, 10):
        r = d + 1
        b.cell(row=r, column=1, value=d)
        b.cell(row=r, column=2, value=f"=COUNTIF(Dados!$E$2:$E${n},A{r})")
        b.cell(row=r, column=3, value=f"=B{r}/SUM($B$2:$B$10)").number_format = "0.0%"
        b.cell(row=r, column=4, value=f"=LOG10(1+1/A{r})").number_format = "0.0%"
        b.cell(row=r, column=5, value=f"=ABS(C{r}-D{r})").number_format = "0.0000"
    b["A12"], b["B12"] = "Compras (≥ R$ 10)", "=SUM(B2:B10)"
    b["A13"], b["B13"] = "MAD", "=AVERAGE(E2:E10)"
    b["B13"].number_format = "0.0000"
    b["A14"], b["B14"] = "Resultado", '=IF(B13<=0.006,"próxima",IF(B13<=0.012,"aceitável",IF(B13<=0.015,"marginal","fora da lei")))'
    for c in ("A12", "A13", "A14"):
        b[c].font = Font(bold=True)
    b.column_dimensions["A"].width = 20

    lim = wb.create_sheet("Limite")
    cabecalho(lim, ["Faixa de (R$)", "até (R$)", "Compras", "Lado do limite"], [14, 12, 12, 18])
    for i, ini in enumerate(range(2500, 4000, 100), 2):
        lim.cell(row=i, column=1, value=ini)
        lim.cell(row=i, column=2, value=ini + 99.99)
        lim.cell(row=i, column=3, value=f'=COUNTIFS(Dados!$D$2:$D${n},">="&A{i},Dados!$D$2:$D${n},"<"&(A{i}+100))')
        lim.cell(row=i, column=4, value=f'=IF(A{i}+100<={LIMITE},"abaixo",IF(A{i}>{LIMITE},"acima","tem o limite"))')
    lim["F2"], lim["G2"] = "Limite 2026 (R$)", LIMITE
    lim["F3"], lim["G3"] = "R$ 200 logo abaixo", f'=COUNTIFS(Dados!$D$2:$D${n},">"&(G2-200),Dados!$D$2:$D${n},"<="&G2)'
    lim["F4"], lim["G4"] = "R$ 200 logo acima", f'=COUNTIFS(Dados!$D$2:$D${n},">"&G2,Dados!$D$2:$D${n},"<="&(G2+200))'
    lim.column_dimensions["F"].width = 20
    for ws in (b, lim):
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(vertical="center")

    destino = AQUI / "cpgf_benford_2026.xlsx"
    wb.save(destino)
    print("ok", destino.name, len(linhas), "compras")


if __name__ == "__main__":
    main()
