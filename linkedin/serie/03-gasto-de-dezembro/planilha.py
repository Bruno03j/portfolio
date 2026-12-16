"""
Monta gasto_de_dezembro_2020_2025.xlsx: os dados do Raio-X e a conta só com fórmulas do Excel.
Depois: powershell -NoProfile -File recalcular.ps1 gasto_de_dezembro_2020_2025.xlsx
Uso: python -I planilha.py
"""
import csv, json
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

AQUI = Path(__file__).resolve().parent
R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
LIN = list(csv.DictReader(open(AQUI / "linhas.csv", encoding="utf-8")))
ARIAL, NEG = Font(name="Arial", size=11), Font(name="Arial", size=11, bold=True)
AZUL = Font(name="Arial", size=11, color="0000FF")
CAB = PatternFill("solid", fgColor="1240E0")
CAB_F = Font(name="Arial", size=11, bold=True, color="FFFFFF")

wb = Workbook()
ws = wb.active; ws.title = "Leia"
texto = [
    "Do artigo à planilha #3: quanto do empenho do ano sai em dezembro",
    "",
    "Fonte: Raio-X da Administração Pública Federal (SEGES/MGI), arquivo orcamento.csv de cada mês, download em repositorio.dados.gov.br/seges/raio-x/ (dados abertos).",
    "Os valores do Raio-X são acumulados no ano até o mês. Empenho de dezembro = acumulado até dezembro menos acumulado até novembro.",
    "Fora da conta: despesa financeira (resultado primário 'financeiro', como juros e amortização da dívida).",
    "Anos: 2020 a 2023 e 2025. Os arquivos de novembro e dezembro de 2024 não estavam no download.",
    "",
    "Aba Dados: valores copiados do Raio-X (texto azul). Aba Conta: só fórmulas. Coluna Código = resultado do meu script em Python; Confere = 'ok' se o Excel chega ao mesmo número.",
    "Estudo de referência: Liebman e Mahoney, American Economic Review 107(11), 2017. Nos EUA, 16,5% do gasto com contratos sai no último mês do ano fiscal (2004 a 2009).",
]
for i, t in enumerate(texto, 1):
    ws.cell(i, 1, t).font = NEG if i == 1 else ARIAL
ws.column_dimensions["A"].width = 150

wd = wb.create_sheet("Dados")
cab = ["ano", "mes", "grupo", "empenhado_acumulado_R$", "liquidado_acumulado_R$"]
for j, c in enumerate(cab, 1):
    x = wd.cell(1, j, c); x.font = CAB_F; x.fill = CAB
for i, r in enumerate(LIN, 2):
    for j, v in enumerate([int(r["ano"]), int(r["mes"]), r["grupo"], float(r["empenhado_acum"]), float(r["liquidado_acum"])], 1):
        x = wd.cell(i, j, v); x.font = AZUL
        if j >= 4: x.number_format = '#,##0.00'
n = len(LIN) + 1
for col, w in zip("ABCDE", (8, 6, 28, 24, 24)):
    wd.column_dimensions[col].width = w

wc = wb.create_sheet("Conta")
cab = ["grupo", "ano", "Empenhado até nov (R$)", "Empenhado até dez (R$)", "Empenhado em dez (R$)", "Parte de dez no ano",
       "Dez / mês médio jan-nov", "Liquidado até dez (R$)", "Não liquidado no ano", "Código: parte dez", "Código: vezes",
       "Código: não liquidado", "Confere"]
for j, c in enumerate(cab, 1):
    x = wc.cell(1, j, c); x.font = CAB_F; x.fill = CAB; x.alignment = Alignment(wrap_text=True)
D = f"Dados!$A$2:$A${n}", f"Dados!$B$2:$B${n}", f"Dados!$C$2:$C${n}", f"Dados!$D$2:$D${n}", f"Dados!$E$2:$E${n}"
lin = 2
for chave, v in R.items():
    g, a = chave.split("|")
    s = lambda col, mes: f'SUMIFS({col},{D[0]},$B{lin},{D[1]},{mes},{D[2]},$A{lin})'
    vals = [g, int(a), "=" + s(D[3], 11), "=" + s(D[3], 12), f"=D{lin}-C{lin}", f"=E{lin}/D{lin}", f"=E{lin}/(C{lin}/11)",
            "=" + s(D[4], 12), f"=1-H{lin}/D{lin}", v["parte_dez"], v["vezes_mes_medio_jan_nov"], v["nao_liquidado_no_ano"],
            f'=IF(AND(ABS(F{lin}-J{lin})<0.0001,ABS(G{lin}-K{lin})<0.01,ABS(I{lin}-L{lin})<0.0001),"ok","DIFERENTE")']
    for j, x in enumerate(vals, 1):
        c = wc.cell(lin, j, x); c.font = AZUL if j in (10, 11, 12) else ARIAL
        c.number_format = {3: '#,##0', 4: '#,##0', 5: '#,##0', 6: '0.0%', 7: '0.00"x"', 8: '#,##0', 9: '0.0%', 10: '0.0%', 11: '0.00"x"', 12: '0.0%'}.get(j, 'General')
    lin += 1
wc.cell(lin + 1, 1, "Conferências ok").font = NEG
wc.cell(lin + 1, 2, f'=COUNTIF(M2:M{lin - 1},"ok")&" de "&COUNTA(M2:M{lin - 1})').font = NEG
for col, w in zip("ABCDEFGHIJKLM", (28, 7, 20, 20, 20, 12, 12, 20, 12, 12, 12, 12, 12)):
    wc.column_dimensions[col].width = w
wc.row_dimensions[1].height = 45
wb.save(AQUI / "gasto_de_dezembro_2020_2025.xlsx")
print("ok", lin - 2, "linhas na Conta")
