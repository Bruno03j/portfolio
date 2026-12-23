"""
Monta caixa_sobrando_2015_2025.xlsx: os balanços da CVM e a conta só com fórmulas do Excel.
Depois: powershell -NoProfile -File recalcular.ps1 caixa_sobrando_2015_2025.xlsx
Uso: python -I planilha.py
"""
import csv, json
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.formula import ArrayFormula

AQUI = Path(__file__).resolve().parent
R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
LIN = list(csv.DictReader(open(AQUI / "linhas.csv", encoding="utf-8")))
ARIAL, NEG = Font(name="Arial", size=11), Font(name="Arial", size=11, bold=True)
AZUL = Font(name="Arial", size=11, color="0000FF")
CAB = PatternFill("solid", fgColor="1240E0")
CAB_F = Font(name="Arial", size=11, bold=True, color="FFFFFF")


def cabecalho(ws, nomes):
    for j, c in enumerate(nomes, 1):
        x = ws.cell(1, j, c); x.font = CAB_F; x.fill = CAB; x.alignment = Alignment(wrap_text=True)
    ws.row_dimensions[1].height = 45


wb = Workbook()
ws = wb.active; ws.title = "Leia"
texto = [
    "Do artigo à planilha #4: caixa sobrando derruba a rentabilidade?",
    "",
    "Fonte: CVM, dados abertos, Demonstrações Financeiras Padronizadas (DFP), consolidado, 2015 a 2025: dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/. Setor: cadastro de companhias abertas da CVM.",
    "Uma linha por companhia e ano (fim do ano t). Valores em R$ mil, como na DFP. O ROE é do ano seguinte (t+1): lucro líquido consolidado (3.11) / PL consolidado (2.03).",
    "Modelo Fleuriet: NCG = clientes (1.01.03) + estoques (1.01.04) - fornecedores (2.01.02); CCL = ativo circulante (1.01) - passivo circulante (2.01); ST = CCL - NCG.",
    "Fora: setor financeiro e holdings sem setor (como no estudo), PL zero ou negativo, quem não entregou a DFP do ano seguinte. O código CVM identifica a companhia; o nome não entra.",
    "",
    "Aba Dados: valores copiados da DFP (texto azul) e as contas em fórmula. Aba Conta: só fórmulas. Coluna Código = resultado do meu script em Python; Confere = 'ok' se o Excel chega ao mesmo número.",
    "Estudo de referência: Perobelli, Famá e Sacramento, Revista Contabilidade & Finanças 27(71), 2016. DOI 10.1590/1808-057x201601530.",
    "Diferenças do estudo: anual (o estudo é trimestral, 1994-2013), medianas em vez de regressão, sem dados de mercado. Associação, não causa.",
]
for i, t in enumerate(texto, 1):
    ws.cell(i, 1, t).font = NEG if i == 1 else ARIAL
ws.column_dimensions["A"].width = 160

wd = wb.create_sheet("Dados")
cab = ["cd_cvm", "ano", "ativo total", "ativo circulante", "passivo circulante", "clientes", "estoques", "fornecedores",
       "PL t+1", "lucro líquido t+1", "NCG", "CCL", "ST", "ST / ativo", "ROE t+1", "tipo Fleuriet", "quinto de ST/ativo"]
cabecalho(wd, cab)
n = len(LIN) + 1
for i, r in enumerate(LIN, 2):
    vals = [r["cd_cvm"], int(r["ano"])] + [float(r[k]) for k in ("ativo", "ac", "pc", "clientes", "estoques", "fornecedores", "pl_t1", "ll_t1")]
    for j, v in enumerate(vals, 1):
        x = wd.cell(i, j, v); x.font = AZUL
        if j >= 3: x.number_format = '#,##0'
    f = [f"=F{i}+G{i}-H{i}", f"=D{i}-E{i}", f"=L{i}-K{i}", f"=M{i}/C{i}", f"=J{i}/I{i}",
         f'=IF(L{i}>0,IF(K{i}<0,"I",IF(M{i}>0,"II","III")),IF(K{i}>0,"IV",IF(M{i}<0,"V","VI")))',
         f"=1+COUNTIF(Conta!$B$3:$B$6,\"<=\"&N{i})"]
    for j, v in enumerate(f, 11):
        x = wd.cell(i, j, v); x.font = ARIAL
        x.number_format = {11: '#,##0', 12: '#,##0', 13: '#,##0', 14: '0.0%', 15: '0.0%'}.get(j, 'General')
for col, w in zip("ABCDEFGHIJKLMNOPQ", (9, 6) + (14,) * 11 + (10, 10, 9, 10)):
    wd.column_dimensions[col].width = w

wc = wb.create_sheet("Conta")
STAT, ROE, TIPO, QUI = (f"Dados!$N$2:$N${n}", f"Dados!$O$2:$O${n}", f"Dados!$P$2:$P${n}", f"Dados!$Q$2:$Q${n}")
wc["A1"] = "Cortes dos quintos de ST/ativo (todos os anos juntos)"; wc["A1"].font = NEG
for k in range(1, 5):
    r = k + 2
    wc.cell(r, 1, f"Corte {k}").font = ARIAL
    c = wc.cell(r, 2, f"=SMALL({STAT},INT(COUNT({STAT})*{k}/5)+1)"); c.font = ARIAL; c.number_format = '0.00%'
    c = wc.cell(r, 3, R["cortes_st_at"][k - 1]); c.font = AZUL; c.number_format = '0.00%'
    wc.cell(r, 4, f'=IF(ABS(B{r}-C{r})<0.000001,"ok","DIFERENTE")').font = ARIAL
wc["C2"], wc["D2"] = "Código", "Confere"

nomes = ["grupo", "linhas", "ST/ativo (mediana)", "ROE t+1 (mediana)", "Com prejuízo em t+1", "Código: linhas",
         "Código: ROE mediana", "Código: prejuízo", "Confere"]
lin = 9
for j, c in enumerate(nomes, 1):
    x = wc.cell(lin, j, c); x.font = CAB_F; x.fill = CAB; x.alignment = Alignment(wrap_text=True)
wc.row_dimensions[lin].height = 45
grupos = [(f"Quinto {q}", QUI, q, R["quintos"][str(q)]) for q in range(1, 6)] + \
         [(f"Tipo {t} ({v['nome']})", TIPO, f'"{t}"', v) for t, v in R["tipos"].items()]
for nome, col, val, cod in grupos:
    lin += 1
    wc.cell(lin, 1, nome).font = ARIAL
    wc.cell(lin, 2, f"=COUNTIF({col},{val})").font = ARIAL
    wc[f"C{lin}"] = ArrayFormula(f"C{lin}", f"=MEDIAN(IF({col}={val},{STAT}))")
    wc[f"D{lin}"] = ArrayFormula(f"D{lin}", f"=MEDIAN(IF({col}={val},{ROE}))")
    wc.cell(lin, 5, f'=COUNTIFS({col},{val},{ROE},"<0")/B{lin}')
    for j, v in ((6, cod["n"]), (7, cod["roe_t1_mediana"]), (8, cod["prejuizo_t1"])):
        wc.cell(lin, j, v).font = AZUL
    wc.cell(lin, 9, f'=IF(AND(B{lin}=F{lin},ABS(D{lin}-G{lin})<0.000001,ABS(E{lin}-H{lin})<0.000001),"ok","DIFERENTE")')
    for j, fmt in ((3, '0.0%'), (4, '0.0%'), (5, '0.0%'), (7, '0.0%'), (8, '0.0%')):
        wc.cell(lin, j).number_format = fmt; wc.cell(lin, j).font = AZUL if j >= 6 else ARIAL
fim = lin
wc.cell(fim + 2, 1, "Conferências ok").font = NEG
wc.cell(fim + 2, 2, f'=COUNTIF(I10:I{fim},"ok")+COUNTIF(D3:D6,"ok")&" de "&(COUNTA(I10:I{fim})+4)').font = NEG
for col, w in zip("ABCDEFGHI", (30, 10, 14, 14, 14, 12, 12, 12, 11)):
    wc.column_dimensions[col].width = w
wb.save(AQUI / "caixa_sobrando_2015_2025.xlsx")
print("ok", len(grupos), "grupos")
