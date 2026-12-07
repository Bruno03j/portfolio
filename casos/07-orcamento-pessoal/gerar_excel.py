#!/usr/bin/env python3
"""
Planilha de conferência do caso 07: a projeção do ano e o custo por servidor feitos só com
fórmulas do Excel, sobre os mesmos dados de dados/. Serve para conferir o código sem ele.

    python -I gerar_excel.py            grava conferencia.xlsx
    python -I gerar_excel.py --conferir lê os valores que o Excel calculou e compara com o Python

Para conferir: abra conferencia.xlsx no Excel, salve (o Excel recalcula) e rode com --conferir.
O build.py faz isso sozinho quando o Excel está instalado (recalcular.ps1).
"""

import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import analise  # noqa: E402

SAIDA = AQUI / "conferencia.xlsx"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
ANOS = [str(a) for a in range(2020, 2027)]
AZUL, AMARELO = "1240E0", "FFF2B3"
REAL = '"R$" #,##0.00'
PCT = "0.00%"


def cab(ws, linha, textos):
    for i, t in enumerate(textos, 1):
        c = ws.cell(linha, i, t)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=AZUL)
        c.alignment = Alignment(wrap_text=True, vertical="center")


def larguras(ws, ls):
    for i, w in enumerate(ls, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def gerar(r):
    wb = Workbook()
    leia = wb.active
    leia.title = "Leia-me"
    linhas = [
        ("Conferência do caso 07: orçamento de pessoal da UFMT, UFMS e UFG", True),
        ("", False),
        ("Fonte: " + r["fonte"] + ". Só despesa primária do grupo Pessoal e encargos sociais.", False),
        ("Os valores do Raio-X são acumulados no ano. Jun/2024 a jun/2025 não foram publicados: as células ficam vazias.", False),
        ("", False),
        ("Abas", True),
        ("Liquidado: liquidado acumulado de cada mês (dado, sem fórmula).", False),
        ("Ultimo_mes: dotação, empenhado, liquidado e pago no último mês publicado (dado).", False),
        ("Projecao: fatia de maio no ano, média, projeção de 2026, sobra e o teste do método nos anos fechados (só fórmulas).", False),
        ("Custo_servidor: liquidado do pessoal ativo / servidores em dez/2025 e a posição entre as universidades federais (fórmulas).", False),
        ("", False),
        ("Células amarelas = fórmulas. Os números têm de bater com a página do caso, ao centavo.", False),
    ]
    for i, (t, b) in enumerate(linhas, 1):
        leia.cell(i, 1, t).font = Font(bold=b, size=14 if i == 1 else 11)
    larguras(leia, [120])

    # ---- Liquidado acumulado por mês
    ws = wb.create_sheet("Liquidado")
    cab(ws, 1, ["Universidade", "Ano"] + MESES)
    pos = {}
    lin = 2
    for s in analise.SIGLAS:
        se = r["u"][s]["serie"]
        for a in ANOS:
            ws.cell(lin, 1, s)
            ws.cell(lin, 2, int(a))
            for m in range(12):
                k = "%s-%02d" % (a, m + 1)
                if k in se:
                    c = ws.cell(lin, 3 + m, se[k]["liquidado"])
                    c.number_format = REAL
            pos[(s, a)] = lin
            lin += 1
    larguras(ws, [13, 7] + [17] * 12)
    ws.freeze_panes = "C2"

    # ---- último mês
    wu = wb.create_sheet("Ultimo_mes")
    cab(wu, 1, ["Universidade", "Mês", "Dotação atualizada", "Empenhado", "Liquidado", "Pago"])
    pu = {}
    for i, s in enumerate(analise.SIGLAS, 2):
        d = r["u"][s]["serie"][r["ultimo"]]
        for j, v in enumerate([s, r["ultimo"], d["dotacao_atualizada"], d["empenhado"], d["liquidado"], d["pago"]], 1):
            c = wu.cell(i, j, v)
            if j > 2:
                c.number_format = REAL
        pu[s] = i
    larguras(wu, [13, 10, 20, 20, 20, 20])

    # ---- projeção (só fórmulas)
    wp = wb.create_sheet("Projecao")
    mm = int(r["ultimo"][5:])
    col_m = get_column_letter(2 + mm)    # coluna do mês do último retrato (mai = G)
    col_d = get_column_letter(2 + 12)    # dezembro = N
    anos_ref = [a for a in ANOS if all((a in r["u"][s]["projecao"]["fatias"]) for s in analise.SIGLAS)]
    cab(wp, 1, ["Universidade"] + ["Fatia %s %s" % (MESES[mm - 1], a) for a in anos_ref] +
        ["Fatia média", "Liquidado até %s/%s" % (MESES[mm - 1], r["ultimo"][:4]), "Projeção do ano", "Dotação atualizada",
         "Sobra (dotação − projeção)", "Liquidado %s" % (int(r["ultimo"][:4]) - 1), "Crescimento"])
    amarelo = PatternFill("solid", fgColor=AMARELO)
    pp = {}
    for i, s in enumerate(analise.SIGLAS, 2):
        wp.cell(i, 1, s)
        cols = []
        for j, a in enumerate(anos_ref, 2):
            L = pos[(s, a)]
            wp.cell(i, j, "=Liquidado!%s%d/Liquidado!%s%d" % (col_m, L, col_d, L)).number_format = "0.0000%"
            cols.append(get_column_letter(j))
        k = 2 + len(anos_ref)
        F = get_column_letter
        wp.cell(i, k, "=AVERAGE(%s%d:%s%d)" % (cols[0], i, cols[-1], i)).number_format = "0.0000%"
        wp.cell(i, k + 1, "=Liquidado!%s%d" % (col_m, pos[(s, r["ultimo"][:4])])).number_format = REAL
        wp.cell(i, k + 2, "=%s%d/%s%d" % (F(k + 1), i, F(k), i)).number_format = REAL
        wp.cell(i, k + 3, "=Ultimo_mes!C%d" % pu[s]).number_format = REAL
        wp.cell(i, k + 4, "=%s%d-%s%d" % (F(k + 3), i, F(k + 2), i)).number_format = REAL
        wp.cell(i, k + 5, "=Liquidado!%s%d" % (col_d, pos[(s, str(int(r["ultimo"][:4]) - 1))])).number_format = REAL
        wp.cell(i, k + 6, "=%s%d/%s%d-1" % (F(k + 2), i, F(k + 5), i)).number_format = PCT
        for j in range(2, k + 7):
            wp.cell(i, j).fill = amarelo
        pp[s] = (i, k)
    # teste: cada ano fechado projetado com a média dos outros anos
    t0 = len(analise.SIGLAS) + 4
    wp.cell(t0 - 1, 1, "Teste do método: cada ano projetado com a média das fatias dos outros anos, contra o dezembro publicado").font = Font(bold=True)
    cab(wp, t0, ["Universidade", "Ano", "Liquidado até %s" % MESES[mm - 1], "Fatia média dos outros anos", "Projeção", "Realizado (dez)", "Erro"])
    lt = t0 + 1
    pt = {}
    for s in analise.SIGLAS:
        i, k = pp[s]
        for j, a in enumerate(anos_ref):
            L = pos[(s, a)]
            cf = get_column_letter(2 + j)
            rng = "$B$%d:$%s$%d" % (i, get_column_letter(1 + len(anos_ref)), i)
            vals = [s, int(a), "=Liquidado!%s%d" % (col_m, L), "=(SUM(%s)-%s%d)/(COUNT(%s)-1)" % (rng, cf, i, rng),
                    "=C%d/D%d" % (lt, lt), "=Liquidado!%s%d" % (col_d, L), "=E%d/F%d-1" % (lt, lt)]
            for jj, v in enumerate(vals, 1):
                c = wp.cell(lt, jj, v)
                c.number_format = {3: REAL, 4: "0.0000%", 5: REAL, 6: REAL, 7: PCT}.get(jj, "General")
                if jj > 2:
                    c.fill = amarelo
            pt[(s, a)] = lt
            lt += 1
    larguras(wp, [13] + [14] * len(anos_ref) + [14, 20, 20, 20, 22, 20, 13])

    # ---- custo por servidor ativo
    wc = wb.create_sheet("Custo_servidor")
    cab(wc, 1, ["Universidade", "Servidores (dez/25)", "Liquidado pessoal ativo 2025", "Custo por servidor ativo", "Posição (1 = maior)"])
    lista = r["comparacao"]["lista"]
    n = len(lista) + 1
    pc = {}
    for i, x in enumerate(sorted(lista, key=lambda x: x["u"]), 2):
        wc.cell(i, 1, x["u"])
        wc.cell(i, 2, x["servidores"])
        wc.cell(i, 3, x["ativos"]).number_format = REAL
        c = wc.cell(i, 4, "=C%d/B%d" % (i, i))
        c.number_format = REAL
        c.fill = amarelo
        c = wc.cell(i, 5, "=RANK(D%d,$D$2:$D$%d)" % (i, n))
        c.fill = amarelo
        if x["u"] in analise.SIGLAS:
            for j in range(1, 6):
                wc.cell(i, j).font = Font(bold=True)
        pc[x["u"]] = i
    larguras(wc, [14, 18, 26, 24, 18])
    wc.freeze_panes = "A2"
    wb.save(SAIDA)
    return pp, pt, pc


def conferir(r):
    """Compara o que o Excel calculou (valores gravados ao salvar) com o Python. Retorna a lista do que foi conferido."""
    wb = load_workbook(SAIDA, data_only=True)
    wp, wc = wb["Projecao"], wb["Custo_servidor"]
    feitos = []
    for i, s in enumerate(analise.SIGLAS, 2):
        p = r["u"][s]["projecao"]
        k = 2 + len(p["fatias"])
        v = {"fatia_media": wp.cell(i, k).value, "projecao": wp.cell(i, k + 2).value, "sobra": wp.cell(i, k + 4).value,
             "crescimento": wp.cell(i, k + 6).value}
        assert v["projecao"] is not None, "a planilha não foi recalculada no Excel"
        assert abs(v["fatia_media"] - p["fatia_media"]) < 1e-6, (s, "fatia", v)
        assert abs(v["projecao"] - p["projecao"]) < 0.01, (s, "projeção", v)
        assert abs(v["sobra"] - p["sobra"]) < 0.01, (s, "sobra", v)
        assert abs(v["crescimento"] - p["crescimento"]) < 1e-6, (s, "crescimento", v)
        feitos.append((s, "projeção", round(v["projecao"], 2)))
    t0 = len(analise.SIGLAS) + 5
    for row in wp.iter_rows(min_row=t0, values_only=True):
        if not row[0]:
            continue
        t = next(x for x in r["u"][row[0]]["projecao"]["teste"] if x["ano"] == str(row[1]))
        assert abs(row[4] - t["projecao"]) < 0.01 and abs(row[6] - t["erro"]) < 1e-6, (row, t)
        feitos.append((row[0], "teste " + str(row[1]), round(row[6], 6)))
    pos = {x["u"]: i + 1 for i, x in enumerate(r["comparacao"]["lista"])}
    custo = {x["u"]: x["custo"] for x in r["comparacao"]["lista"]}
    for row in wc.iter_rows(min_row=2, values_only=True):
        assert abs(row[3] - custo[row[0]]) < 0.01 and row[4] == pos[row[0]], (row, custo[row[0]], pos[row[0]])
    feitos.append(("todas", "custo e posição", len(custo)))
    return feitos


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    res = analise.calcular()
    if "--conferir" in sys.argv:
        for f in conferir(res):
            print("ok", *f)
    else:
        gerar(res)
        print("gravado", SAIDA)
