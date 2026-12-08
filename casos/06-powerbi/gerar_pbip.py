#!/usr/bin/env python3
"""
Gera o caso 06: a DRE da Arvoredo Moda como projeto do Power BI (PBIP).

    python -I gerar_pbip.py

Grava, nesta pasta:
- dados/*.csv: as 4 tabelas da DRE copiadas da base (seed 2026). O Power BI lê
  essas cópias direto do GitHub, então o relatório abre e atualiza em qualquer
  máquina e no Power BI Service sem gateway;
- ArvoredoDRE.pbip, ArvoredoDRE.SemanticModel/ e ArvoredoDRE.Report/: o projeto.
  Abra o .pbip no Power BI Desktop;
- medidas.dax: todas as medidas, para ler sem abrir o Power BI;
- numeros_esperados.md: os números que o relatório tem de mostrar, calculados
  em SQL sobre a mesma base (conferência).

Formato: modelo semântico em model.bim (TMSL) e relatório em PBIR (uma pasta
por página e um visual.json por visual), como o Power BI Desktop grava.
"""

import json
import shutil
import sys
import uuid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ / "casos" / "comum"))
from carregar_sqlite import conectar  # noqa: E402

NOME = "ArvoredoDRE"
CAMINHO_GITHUB = "Bruno03j/portfolio/main/casos/06-powerbi/dados/"
TABELAS = ["dim_loja", "dim_conta", "dim_calendario", "fato_lancamento"]
TEMA_BASE = "Fluent2-CY26SU09"
FONTE = "Segoe UI"
COBALTO, TINTA = "#1240E0", "#0B0F1A"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
V_VISUAL = SCHEMA + "item/report/definition/visualContainer/2.13.0/schema.json"
V_PAGINA = SCHEMA + "item/report/definition/page/2.1.0/schema.json"


def guid(*partes):
    """Identificador estável: regerar o projeto não muda os ids."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "arvoredo-dre/" + "/".join(partes)))


# ---------------------------------------------------------------- Power Query (M)
def m_csv(tabela, tipos, passos=""):
    """Lê o CSV do GitHub no padrão brasileiro (; e vírgula decimal)."""
    primeira = tipos[0][0]
    lista = ", ".join('{"%s", %s}' % (c, t) for c, t in tipos)
    return [
        "let",
        '    Fonte = Csv.Document(Web.Contents("https://raw.githubusercontent.com/", [RelativePath = CaminhoDados & "%s.csv"]), [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),' % tabela,
        "    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true]),",
        "    // o arquivo tem BOM: garante o nome da primeira coluna",
        '    Primeira = Table.RenameColumns(Cabecalho, {{Table.ColumnNames(Cabecalho){0}, "%s"}}),' % primeira,
        "    Tipos = Table.TransformColumnTypes(Primeira, {%s}, \"pt-BR\")%s" % (lista, "," if passos else ""),
    ] + ([passos] if passos else []) + ["in", "    " + ("Resultado" if passos else "Tipos")]


M_LOJA = m_csv("dim_loja", [("id_loja", "type text"), ("nome", "type text"), ("cidade", "type text"), ("uf", "type text"),
                            ("tipo", "type text"), ("area_m2", "Int64.Type"), ("data_abertura", "type date")],
               '    Resultado = Table.AddColumn(Tipos, "Loja", each [id_loja] & " · " & [nome], type text)')
M_CONTA = m_csv("dim_conta", [("codigo_conta", "type text"), ("conta", "type text"), ("grupo", "type text"),
                              ("ordem_grupo", "Int64.Type"), ("ordem_conta", "Int64.Type")],
                "\n".join([
                    "    // o Power BI não diferencia maiúscula: conta e Conta seriam a mesma coluna",
                    '    Nome = Table.RenameColumns(Tipos, {{"conta", "nome_conta"}}),',
                    '    Resultado = Table.AddColumn(Nome, "Conta", each [codigo_conta] & " " & [nome_conta], type text)']))
M_CAL = m_csv("dim_calendario", [("data", "type date"), ("ano", "Int64.Type"), ("mes", "Int64.Type"), ("nome_mes", "type text"),
                                 ("competencia", "type text"), ("trimestre", "Int64.Type"), ("dia", "Int64.Type"),
                                 ("dia_semana", "type text"), ("semana_inicio", "type date"), ("semana_fim", "type date"),
                                 ("feriado", "type text"), ("evento", "type text")],
              "\n".join([
                  '    Num = Table.RenameColumns(Tipos, {{"trimestre", "num_trimestre"}}),',
                  '    Mes = Table.AddColumn(Num, "Mês", each [nome_mes] & "/" & Text.End(Text.From([ano]), 2), type text),',
                  '    MesNum = Table.AddColumn(Mes, "MesNum", each [ano] * 100 + [mes], Int64.Type),',
                  '    Resultado = Table.AddColumn(MesNum, "Trimestre", each Text.From([num_trimestre]) & "º tri", type text)']))
M_LANC = m_csv("fato_lancamento", [("id_lancamento", "Int64.Type"), ("data", "type date"), ("competencia", "type text"),
                                   ("id_loja", "type text"), ("codigo_conta", "type text"), ("historico", "type text"),
                                   ("documento", "type text"), ("valor", "Currency.Type")],
               "\n".join([
                   '    Competencia = Table.AddColumn(Tipos, "data_competencia", each Date.FromText([competencia] & "-01"), type date),',
                   "    // vez = quantas vezes o mesmo documento já apareceu (por data e id): da 2ª em diante é lançamento em dobro",
                   '    Ordem = Table.Sort(Competencia, {{"documento", Order.Ascending}, {"data", Order.Ascending}, {"id_lancamento", Order.Ascending}}),',
                   '    Grupos = Table.Group(Ordem, {"documento"}, {{"linhas", each Table.AddIndexColumn(_, "vez", 1, 1, Int64.Type), type table}}),',
                   '    Linhas = Table.ExpandTableColumn(Grupos, "linhas", {"id_lancamento", "data", "competencia", "id_loja", "codigo_conta", "historico", "valor", "data_competencia", "vez"}),',
                   '    Tipos2 = Table.TransformColumnTypes(Linhas, {{"id_lancamento", Int64.Type}, {"data", type date}, {"competencia", type text}, {"id_loja", type text}, {"codigo_conta", type text}, {"historico", type text}, {"documento", type text}, {"valor", Currency.Type}, {"data_competencia", type date}, {"vez", Int64.Type}}),',
                   '    Reforma = Table.AddColumn(Tipos2, "nao_recorrente", each Text.StartsWith([historico], "Reforma") or [vez] > 1, type logical),',
                   '    Resultado = Table.AddColumn(Reforma, "Tipo", each if Text.StartsWith([historico], "Reforma") then "Não recorrente: reforma da loja" else if [vez] > 1 then "Não recorrente: documento lançado em dobro" else "Recorrente", type text)']))
LINHAS_DRE = [(1, "Receita bruta de vendas", "valor"), (2, "(−) Deduções", "valor"), (3, "Receita líquida", "subtotal"),
              (4, "(−) CMV", "valor"), (5, "Lucro bruto", "subtotal"), (6, "(−) Pessoal", "valor"),
              (7, "(−) Ocupação", "valor"), (8, "(−) Comerciais", "valor"), (9, "(−) Administrativas", "valor"),
              (10, "EBITDA reportado", "subtotal"), (11, "(+) Itens não recorrentes", "ajuste"), (12, "EBITDA ajustado", "subtotal")]
M_LINHAS = ["let",
            "    Fonte = #table(type table [Ordem = Int64.Type, Linha = text, Tipo = text], {",
            ",\n".join('        {%d, "%s", "%s"}' % l for l in LINHAS_DRE),
            "    })",
            "in", "    Fonte"]

# ---------------------------------------------------------------- medidas (DAX)
REAL, PCT, VAR = '"R$" #,0', "0.0%", '"▲ "0.0%;"▼ "0.0%;0.0%'
GRUPOS = ["Receita bruta", "Deduções", "CMV", "Pessoal", "Ocupação", "Comerciais", "Administrativas"]
MEDIDAS = [
    ("1 Base", "Valor", "SUM ( fato_lancamento[valor] )", REAL),
] + [("1 Base", g, 'CALCULATE ( [Valor], dim_conta[grupo] = "%s" )' % g, REAL) for g in GRUPOS] + [
    ("2 DRE", "Receita líquida", "[Receita bruta] + [Deduções]", REAL),
    ("2 DRE", "Lucro bruto", "[Receita líquida] + [CMV]", REAL),
    ("2 DRE", "Despesas operacionais", "[Pessoal] + [Ocupação] + [Comerciais] + [Administrativas]", REAL),
    ("2 DRE", "EBITDA", "[Lucro bruto] + [Despesas operacionais]", REAL),
    ("2 DRE", "Não recorrentes", "CALCULATE ( [Valor], fato_lancamento[nao_recorrente] = TRUE () )", REAL),
    ("2 DRE", "EBITDA ajustado", "[EBITDA] - [Não recorrentes]", REAL),
    ("2 DRE", "Margem bruta %", "DIVIDE ( [Lucro bruto], [Receita líquida] )", PCT),
    ("2 DRE", "Margem EBITDA ajustada %", "DIVIDE ( [EBITDA ajustado], [Receita líquida] )", PCT),
    ("3 Ano anterior", "Receita líquida AA", "CALCULATE ( [Receita líquida], SAMEPERIODLASTYEAR ( dim_calendario[data] ) )", REAL),
    ("3 Ano anterior", "Receita líquida Var %",
     "VAR aa = [Receita líquida AA]\nRETURN IF ( NOT ISBLANK ( aa ), DIVIDE ( [Receita líquida] - aa, ABS ( aa ) ) )", VAR),
    ("3 Ano anterior", "EBITDA ajustado AA", "CALCULATE ( [EBITDA ajustado], SAMEPERIODLASTYEAR ( dim_calendario[data] ) )", REAL),
    ("3 Ano anterior", "Margem bruta AA %", "CALCULATE ( [Margem bruta %], SAMEPERIODLASTYEAR ( dim_calendario[data] ) )", PCT),
    ("4 Mesmas lojas", "Receita mesmas lojas",
     "-- loja comparável no mês: aberta antes do 1º dia do mesmo mês do ano anterior\n"
     "SUMX (\n    VALUES ( dim_calendario[competencia] ),\n    VAR inicio = CALCULATE ( MIN ( dim_calendario[data] ) )\n"
     "    VAR corte = EDATE ( inicio, -12 )\n    RETURN\n        CALCULATE (\n            [Receita bruta],\n"
     "            FILTER ( ALL ( dim_loja[data_abertura] ), dim_loja[data_abertura] < corte )\n        )\n)", REAL),
    ("4 Mesmas lojas", "Receita mesmas lojas AA",
     "-- as mesmas lojas, no mesmo mês do ano anterior\n"
     "SUMX (\n    VALUES ( dim_calendario[competencia] ),\n    VAR inicio = CALCULATE ( MIN ( dim_calendario[data] ) )\n"
     "    VAR corte = EDATE ( inicio, -12 )\n    VAR fimAA = EOMONTH ( inicio, -12 )\n    RETURN\n        CALCULATE (\n"
     "            [Receita bruta],\n            REMOVEFILTERS ( dim_calendario ),\n"
     "            FILTER ( ALL ( dim_calendario[data] ), dim_calendario[data] >= corte && dim_calendario[data] <= fimAA ),\n"
     "            FILTER ( ALL ( dim_loja[data_abertura] ), dim_loja[data_abertura] < corte )\n        )\n)", REAL),
    ("4 Mesmas lojas", "Vendas mesmas lojas %",
     "VAR aa = [Receita mesmas lojas AA]\nRETURN IF ( aa <> 0, DIVIDE ( [Receita mesmas lojas], aa ) - 1 )", VAR),
    ("5 Linhas da DRE", "DRE Valor",
     "SWITCH (\n    SELECTEDVALUE ( 'Linhas DRE'[Ordem] ),\n    1, [Receita bruta],\n    2, [Deduções],\n    3, [Receita líquida],\n"
     "    4, [CMV],\n    5, [Lucro bruto],\n    6, [Pessoal],\n    7, [Ocupação],\n    8, [Comerciais],\n    9, [Administrativas],\n"
     "    10, [EBITDA],\n    11, - [Não recorrentes],\n    12, [EBITDA ajustado]\n)", REAL),
    ("5 Linhas da DRE", "DRE Ano anterior", "CALCULATE ( [DRE Valor], SAMEPERIODLASTYEAR ( dim_calendario[data] ) )", REAL),
    ("5 Linhas da DRE", "DRE Var %",
     "-- sobre o valor absoluto: ▲ é sempre melhor, também nas linhas de custo\n"
     "VAR aa = [DRE Ano anterior]\nRETURN IF ( NOT ISBLANK ( aa ) && aa <> 0, DIVIDE ( [DRE Valor] - aa, ABS ( aa ) ) )", VAR),
    ("5 Linhas da DRE", "DRE % da receita líquida", "DIVIDE ( [DRE Valor], [Receita líquida] )", PCT),
]


# ---------------------------------------------------------------- modelo (model.bim)
def coluna(nome, tipo, chave=False, ordenar=None, oculta=False, formato=None, resumo="none"):
    c = {"name": nome, "dataType": tipo, "lineageTag": guid("col", nome), "sourceColumn": nome, "summarizeBy": resumo}
    if chave:
        c["isKey"] = True
    if ordenar:
        c["sortByColumn"] = ordenar
    if oculta:
        c["isHidden"] = True
    if formato:
        c["formatString"] = formato
    return c


def tabela(nome, colunas, m, extra=None):
    t = {"name": nome, "lineageTag": guid("tab", nome), "columns": colunas,
         "partitions": [{"name": nome, "mode": "import", "source": {"type": "m", "expression": m}}],
         "annotations": [{"name": "PBI_ResultType", "value": "Table"}]}
    t.update(extra or {})
    return t


def modelo():
    tabelas = [
        tabela("dim_loja", [coluna("id_loja", "string", chave=True), coluna("nome", "string"), coluna("cidade", "string"),
                            coluna("uf", "string"), coluna("tipo", "string"), coluna("area_m2", "int64", resumo="sum"),
                            coluna("data_abertura", "dateTime", formato="dd/mm/yyyy"), coluna("Loja", "string")], M_LOJA),
        tabela("dim_conta", [coluna("codigo_conta", "string", chave=True), coluna("nome_conta", "string"),
                             coluna("grupo", "string", ordenar="ordem_grupo"), coluna("ordem_grupo", "int64", oculta=True),
                             coluna("ordem_conta", "int64", oculta=True), coluna("Conta", "string", ordenar="ordem_conta")], M_CONTA),
        tabela("dim_calendario", [coluna("data", "dateTime", chave=True, formato="dd/mm/yyyy"), coluna("ano", "int64"),
                                  coluna("mes", "int64"), coluna("nome_mes", "string"), coluna("competencia", "string"),
                                  coluna("num_trimestre", "int64"), coluna("dia", "int64"), coluna("dia_semana", "string"),
                                  coluna("semana_inicio", "dateTime", formato="dd/mm/yyyy"), coluna("semana_fim", "dateTime", formato="dd/mm/yyyy"),
                                  coluna("feriado", "string"), coluna("evento", "string"),
                                  coluna("Mês", "string", ordenar="MesNum"), coluna("MesNum", "int64", oculta=True),
                                  coluna("Trimestre", "string")], M_CAL, {"dataCategory": "Time"}),
        tabela("fato_lancamento", [coluna("id_lancamento", "int64"), coluna("data", "dateTime", formato="dd/mm/yyyy"),
                                   coluna("competencia", "string"), coluna("id_loja", "string", oculta=True),
                                   coluna("codigo_conta", "string", oculta=True), coluna("historico", "string"),
                                   coluna("documento", "string"), coluna("valor", "decimal", formato=REAL, resumo="sum"),
                                   coluna("data_competencia", "dateTime", oculta=True, formato="dd/mm/yyyy"),
                                   coluna("vez", "int64", oculta=True), coluna("nao_recorrente", "boolean"),
                                   coluna("Tipo", "string")], M_LANC),
        tabela("Linhas DRE", [coluna("Ordem", "int64", oculta=True), coluna("Linha", "string", ordenar="Ordem"),
                              coluna("Tipo", "string", oculta=True)], M_LINHAS),
        {"name": "Medidas", "lineageTag": guid("tab", "Medidas"),
         "columns": [{"name": "Placeholder", "dataType": "string", "isHidden": True, "isNameInferred": False,
                      "lineageTag": guid("col", "Medidas.Placeholder"), "sourceColumn": "[Placeholder]", "type": "calculatedTableColumn"}],
         "partitions": [{"name": "Medidas", "mode": "import", "source": {"type": "calculated", "expression": 'DATATABLE("Placeholder",STRING,{{""}})'}}],
         "measures": [{"name": n, "expression": e, "formatString": f, "displayFolder": pasta, "lineageTag": guid("med", n)}
                      for pasta, n, e, f in MEDIDAS]},
    ]
    rel = [("fato_lancamento", "data_competencia", "dim_calendario", "data"),
           ("fato_lancamento", "id_loja", "dim_loja", "id_loja"),
           ("fato_lancamento", "codigo_conta", "dim_conta", "codigo_conta")]
    return {
        "compatibilityLevel": 1606,
        "model": {
            "culture": "pt-BR", "sourceQueryCulture": "pt-BR", "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "tables": tabelas,
            "relationships": [{"name": guid("rel", a, b), "fromTable": a, "fromColumn": b, "toTable": c, "toColumn": d} for a, b, c, d in rel],
            "expressions": [{"name": "CaminhoDados", "kind": "m", "lineageTag": guid("par", "CaminhoDados"),
                             "expression": '"%s" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]' % CAMINHO_GITHUB,
                             "annotations": [{"name": "PBI_ResultType", "value": "Text"}]}],
            "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
                            {"name": "PBI_QueryOrder", "value": json.dumps(["CaminhoDados"] + TABELAS + ["Linhas DRE"])},
                            {"name": "PBI_ProTooling", "value": '["DevMode"]'}],
        },
    }


# ---------------------------------------------------------------- relatório (PBIR)
def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def cor(c):
    return {"solid": {"color": lit("'%s'" % c)}}


def campo(entidade, prop, medida=False):
    return {("Measure" if medida else "Column"): {"Expression": {"SourceRef": {"Entity": entidade}}, "Property": prop}}


def proj(entidade, prop, medida=False, nome=None):
    p = {"field": campo(entidade, prop, medida), "queryRef": "%s.%s" % (entidade, prop), "nativeQueryRef": prop}
    if not medida:
        p["active"] = True
    if nome:
        p["displayName"] = nome
    return p


def M(prop, nome=None):
    return proj("Medidas", prop, True, nome)


def moldura(titulo, tam=14):
    o = {"title": [{"properties": {"show": lit("true" if titulo else "false"), "text": lit("'%s'" % (titulo or "").replace("'", "''")),
                                    "fontSize": lit("%dD" % tam), "fontFamily": lit("'%s'" % FONTE), "fontColor": cor(TINTA)}}],
         "background": [{"properties": {"show": lit("true"), "color": cor("#FFFFFF"), "transparency": lit("0D")}}],
         "border": [{"properties": {"show": lit("true"), "color": cor("#C9D3F2"), "radius": lit("8D")}}]}
    return o


def visual(nome, tipo, x, y, w, h, papeis=None, objetos=None, titulo=None, ordem=None, filtro=None, tam_titulo=14):
    v = {"visualType": tipo, "drillFilterOtherVisuals": True, "visualContainerObjects": moldura(titulo, tam_titulo)}
    if papeis:
        v["query"] = {"queryState": {k: {"projections": p} for k, p in papeis.items()}}
        if ordem:
            v["query"]["sortDefinition"] = {"sort": [{"field": ordem[0], "direction": ordem[1]}], "isDefaultSort": True}
    if objetos:
        v["objects"] = objetos
    return {"$schema": V_VISUAL, "name": nome, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}


def texto(nome, x, y, w, h, linhas):
    """linhas: [(texto, tamanho_pt, negrito, cor)]"""
    par = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": FONTE, "fontSize": "%dpt" % s, "color": c,
                                                     **({"fontWeight": "bold"} if b else {})}}]} for t, s, b, c in linhas]
    v = visual(nome, "textbox", x, y, w, h)
    v["visual"]["visualContainerObjects"]["background"] = [{"properties": {"show": lit("false")}}]
    v["visual"]["visualContainerObjects"]["border"] = [{"properties": {"show": lit("false")}}]
    v["visual"]["objects"] = {"general": [{"properties": {"paragraphs": par}}]}
    return v


# faixa de cima (segmentações e cartões): 80 de altura, testado no Power BI Desktop em 08/12/2026
FAIXA_Y, FAIXA_H = 86, 80


def cartao(nome, x, y, w, h, medida, titulo):
    """Valor em cima e o nome embaixo (rótulo do próprio cartão): título + valor não cabiam na faixa."""
    if y == 92:
        y, h = FAIXA_Y, FAIXA_H
    return visual(nome, "card", x, y, w, h, {"Values": [M(medida, titulo)]},
                  {"labels": [{"properties": {"fontSize": lit("15D"), "color": cor(COBALTO), "labelDisplayUnits": lit("0D"), "labelPrecision": lit("1L")}}],
                   "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("9D"), "color": cor(TINTA)}}]})


def segmentacao(nome, x, y, w, h, entidade, prop, titulo, unico=False, padrao=None):
    if y == 92:
        y, h = FAIXA_Y, FAIXA_H
    obj = {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
           "selection": [{"properties": {"singleSelect": lit("true" if unico else "false")}}]}
    if padrao is not None:  # seleção inicial gravada na segmentação
        obj["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2, "From": [{"Name": "t", "Entity": entidade, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop}}],
                                             "Values": [[{"Literal": {"Value": padrao}}]]}}}]}}}}]
    return visual(nome, "slicer", x, y, w, h, {"Values": [proj(entidade, prop, nome=titulo)]}, obj, titulo, tam_titulo=10)


def tabela_fmt(tam="11D"):
    return {"grid": [{"properties": {"textSize": lit(tam)}}], "rowHeaders": [{"properties": {"fontSize": lit(tam)}}],
            "columnHeaders": [{"properties": {"fontSize": lit(tam), "fontColor": cor(TINTA)}}],
            "values": [{"properties": {"fontSize": lit(tam)}}]}


def paginas():
    cab = lambda p, t, s: [texto(p + "_titulo", 24, 12, 900, 44, [(t, 22, True, TINTA)]),
                           texto(p + "_sub", 24, 54, 1232, 30, [(s, 12, False, TINTA)])]
    fonte = lambda p, s: texto(p + "_fonte", 24, 688, 1232, 26, [(s, 10, False, TINTA)])
    ano = lambda p: segmentacao(p + "_ano", 24, 92, 150, 64, "dim_calendario", "ano", "Ano", True, "2026L")
    tri = lambda p, x: segmentacao(p + "_tri", x, 92, 170, 64, "dim_calendario", "Trimestre", "Trimestre")
    loja = lambda p, x: segmentacao(p + "_loja", x, 92, 300, 64, "dim_loja", "Loja", "Loja")
    mes_ordem = (campo("dim_calendario", "Mês"), "Ascending")
    dre = [
        *cab("dre", "DRE comparativo · Arvoredo Moda", "Período escolhido contra o mesmo período do ano anterior. ▲ melhor, ▼ pior (também nas linhas de custo). Rede fictícia."),
        ano("dre"), tri("dre", 186), loja("dre", 368),
        cartao("dre_rl", 680, 92, 140, 64, "Receita líquida", "Receita líquida"),
        cartao("dre_mb", 828, 92, 140, 64, "Margem bruta %", "Margem bruta"),
        cartao("dre_eb", 976, 92, 140, 64, "Margem EBITDA ajustada %", "Margem EBITDA aj."),
        cartao("dre_sss", 1124, 92, 132, 64, "Vendas mesmas lojas %", "Mesmas lojas"),
        visual("dre_matriz", "pivotTable", 24, 168, 700, 512,
               {"Rows": [proj("Linhas DRE", "Linha", nome="Linha da DRE")],
                "Values": [M("DRE Valor", "Período"), M("DRE Ano anterior", "Ano anterior"), M("DRE Var %", "Var. %"),
                           M("DRE % da receita líquida", "% da receita líquida")]},
               {**tabela_fmt("12D"), "subTotals": [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}]},
               "DRE do período (R$)"),
        visual("dre_mensal", "lineChart", 736, 168, 520, 512,
               {"Category": [proj("dim_calendario", "Mês", nome="Mês")],
                "Y": [M("EBITDA ajustado", "EBITDA ajustado"), M("EBITDA ajustado AA", "Ano anterior")]},
               {"legend": [{"properties": {"show": lit("true"), "position": lit("'Top'"), "fontSize": lit("11D")}}],
                "categoryAxis": [{"properties": {"fontSize": lit("11D")}}], "valueAxis": [{"properties": {"fontSize": lit("11D")}}]},
               "EBITDA ajustado por mês, contra o ano anterior", ordem=mes_ordem),
        fonte("dre", "Fonte: lançamentos contábeis da base fictícia (fato_lancamento), por competência. Ajustado = sem reforma de loja e sem documento lançado em dobro."),
    ]
    lojas = [
        *cab("lojas", "Resultado por loja", "Receita, margem e EBITDA ajustado de cada loja no período escolhido. Mesmas lojas: só lojas abertas há mais de um ano."),
        ano("lojas"), tri("lojas", 186),
        cartao("lojas_eb", 368, 92, 220, 64, "EBITDA ajustado", "EBITDA ajustado (R$)"),
        cartao("lojas_nr", 596, 92, 220, 64, "Não recorrentes", "Custos não recorrentes (R$)"),
        visual("lojas_tabela", "pivotTable", 24, 168, 870, 512,
               {"Rows": [proj("dim_loja", "Loja", nome="Loja")],
                "Values": [M("Receita líquida", "Receita líquida"), M("Receita líquida Var %", "Var. %"), M("Margem bruta %", "Margem bruta"),
                           M("EBITDA ajustado", "EBITDA ajustado"), M("Margem EBITDA ajustada %", "Margem EBITDA aj.")]},
               {**tabela_fmt("11D"), "subTotals": [{"properties": {"rowSubtotals": lit("true")}}]}, "Lojas (R$)"),
        visual("lojas_barras", "clusteredBarChart", 906, 168, 350, 512,
               {"Category": [proj("dim_loja", "Loja", nome="Loja")], "Y": [M("Margem EBITDA ajustada %", "Margem EBITDA ajustada")]},
               {"categoryAxis": [{"properties": {"fontSize": lit("10D")}}], "valueAxis": [{"properties": {"fontSize": lit("10D")}}],
                "labels": [{"properties": {"show": lit("true"), "fontSize": lit("10D")}}],
                "dataPoint": [{"properties": {"fill": cor(COBALTO)}}]},
               "Margem EBITDA ajustada por loja", ordem=(campo("Medidas", "Margem EBITDA ajustada %", True), "Descending")),
        fonte("lojas", "Fonte: lançamentos contábeis da base fictícia, por loja e competência. A L10 abriu em jul/25 e só entra no comparável um ano depois."),
    ]
    lanc = [
        *cab("lanc", "Lançamentos: de onde vem cada número", "Todos os lançamentos do período. Filtre o tipo para ver só os itens não recorrentes que saem do EBITDA ajustado."),
        ano("lanc"), loja("lanc", 186),
        segmentacao("lanc_tipo", 498, 92, 420, 64, "fato_lancamento", "Tipo", "Tipo de lançamento"),
        cartao("lanc_total", 930, 92, 326, 64, "Valor", "Soma dos lançamentos filtrados (R$)"),
        visual("lanc_tabela", "tableEx", 24, 168, 1232, 512,
               {"Values": [proj("fato_lancamento", "data", nome="Data"), proj("fato_lancamento", "competencia", nome="Competência"),
                           proj("dim_loja", "Loja", nome="Loja"), proj("dim_conta", "Conta", nome="Conta"),
                           proj("fato_lancamento", "historico", nome="Histórico"), proj("fato_lancamento", "documento", nome="Documento"),
                           proj("fato_lancamento", "Tipo", nome="Tipo"), M("Valor", "Valor (R$)")]},
               tabela_fmt("11D"), "Lançamentos", ordem=(campo("Medidas", "Valor", True), "Ascending")),
        fonte("lanc", "Fonte: fato_lancamento da base fictícia. Não recorrente: histórico começa com Reforma, ou o mesmo documento aparece pela 2ª vez."),
    ]
    return [("dre", "DRE", dre), ("lojas", "Lojas", lojas), ("lancamentos", "Lançamentos", lanc)]


def nomes_unicos(modelo):
    """O Power BI Desktop não diferencia maiúscula de minúscula: 'conta' e 'Conta' na mesma tabela
    impedem o projeto de abrir ("O item 'Conta' já existe na coleção"). O esquema JSON não pega isso."""
    for t in modelo["model"]["tables"]:
        vistos = {}
        for tipo in ("columns", "measures", "hierarchies"):
            for x in t.get(tipo, []):
                chave = x["name"].casefold()
                assert chave not in vistos, "tabela %s: '%s' e '%s' têm o mesmo nome para o Power BI" % (t["name"], vistos[chave], x["name"])
                vistos[chave] = x["name"]
    tabelas = [t["name"].casefold() for t in modelo["model"]["tables"]]
    assert len(tabelas) == len(set(tabelas)), "tabelas com o mesmo nome"


def gravar(caminho, obj):
    if caminho.name == "model.bim":
        nomes_unicos(obj)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def plataforma(tipo, nome):
    return {"$schema": SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": tipo, "displayName": nome}, "config": {"version": "2.0", "logicalId": guid("item", tipo)}}


def relatorio(destino):
    gravar(destino / ".platform", plataforma("Report", "Arvoredo Moda · DRE"))
    gravar(destino / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                         "datasetReference": {"byPath": {"path": "../%s.SemanticModel" % NOME}}})
    d = destino / "definition"
    gravar(d / "version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    tema = {"name": "Arvoredo", "dataColors": [COBALTO, "#E0115F", "#08703A", "#B8202A", "#7A5AF8", "#0B8FA8", "#C77700", "#4B5563"],
            "foreground": TINTA, "background": "#FFFFFF", "tableAccent": COBALTO, "textClasses": {
                "label": {"fontFace": FONTE, "fontSize": 11, "color": TINTA}, "title": {"fontFace": FONTE, "fontSize": 14, "color": TINTA},
                "callout": {"fontFace": FONTE, "fontSize": 20, "color": COBALTO}}}
    gravar(destino / "StaticResources" / "RegisteredResources" / "Arvoredo.json", tema)
    base = destino / "StaticResources" / "SharedResources" / "BaseThemes" / (TEMA_BASE + ".json")
    base.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(AQUI / "recursos" / (TEMA_BASE + ".json"), base)
    versao = {"visual": "2.13.0", "report": "3.4.0", "page": "2.3.1"}
    gravar(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {"baseTheme": {"name": TEMA_BASE, "reportVersionAtImport": versao, "type": "SharedResources"},
                            "customTheme": {"name": "Arvoredo.json", "reportVersionAtImport": versao, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": TEMA_BASE, "path": "BaseThemes/%s.json" % TEMA_BASE, "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "Arvoredo.json", "path": "Arvoredo.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    pags = paginas()
    gravar(d / "pages" / "pages.json", {"$schema": SCHEMA + "item/report/definition/pagesMetadata/1.1.0/schema.json",
                                         "pageOrder": [p for p, _, _ in pags], "activePageName": pags[0][0]})
    for p, nome, visuais in pags:
        gravar(d / "pages" / p / "page.json", {"$schema": V_PAGINA, "name": p, "displayName": nome, "displayOption": "FitToPage",
                                                "height": 720, "width": 1280,
                                                "objects": {"background": [{"properties": {"color": cor("#EEF2FF"), "transparency": lit("0D")}}]}})
        nomes = set()
        for v in visuais:
            assert v["name"] not in nomes, v["name"]
            nomes.add(v["name"])
            gravar(d / "pages" / p / "visuals" / v["name"] / "visual.json", v)
    return sum(len(v) for _, _, v in pags)


# ---------------------------------------------------------------- conferência
def esperados():
    con = conectar()
    sql = """
    WITH l AS (
        SELECT l.*, c.grupo, ROW_NUMBER() OVER (PARTITION BY documento ORDER BY data, id_lancamento) AS vez
        FROM fato_lancamento l JOIN dim_conta c USING (codigo_conta)
    )
    SELECT SUM(CASE WHEN grupo IN ('Receita bruta','Deduções') THEN valor END),
           SUM(CASE WHEN grupo IN ('Receita bruta','Deduções','CMV') THEN valor END),
           SUM(valor),
           SUM(CASE WHEN historico LIKE 'Reforma%' OR vez > 1 THEN valor ELSE 0 END)
    FROM l WHERE competencia BETWEEN :a AND :b"""
    sss_sql = """
    SELECT SUM(CASE WHEN substr(v.competencia,1,4) = :ano THEN v.valor END),
           SUM(CASE WHEN substr(v.competencia,1,4) <> :ano THEN v.valor END)
    FROM fato_lancamento v JOIN dim_loja lj USING (id_loja)
    WHERE v.codigo_conta = '1.1'
      AND ((v.competencia BETWEEN :a AND :b AND lj.data_abertura < printf('%04d', CAST(substr(v.competencia,1,4) AS INT) - 1) || substr(v.competencia,5) || '-01')
        OR (v.competencia BETWEEN :aa AND :ba AND lj.data_abertura < v.competencia || '-01'))"""
    linhas = []
    for nome, a, b in [("Ano 2026", "2026-01", "2026-12"), ("1º tri 2026", "2026-01", "2026-03"), ("2º tri 2026", "2026-04", "2026-06"),
                       ("3º tri 2026", "2026-07", "2026-09"), ("4º tri 2026", "2026-10", "2026-12")]:
        rl, lb, eb, nr = con.execute(sql, {"a": a, "b": b}).fetchone()
        rl_aa = con.execute(sql, {"a": "2025" + a[4:], "b": "2025" + b[4:]}).fetchone()[0]
        s_at, s_aa = con.execute(sss_sql, {"ano": "2026", "a": a, "b": b, "aa": "2025" + a[4:], "ba": "2025" + b[4:]}).fetchone()
        linhas.append((nome, rl, rl / rl_aa - 1, lb / rl, eb, nr, eb - nr, (eb - nr) / rl, s_at / s_aa - 1))
    return linhas


TEXTOS = {
    "dre": ("DRE do período contra o ano anterior", [
        "A matriz monta a DRE linha a linha com uma tabela de apoio (Linhas DRE) e uma medida SWITCH: da receita bruta ao EBITDA ajustado, com ano anterior, variação e peso na receita líquida.",
        "O gráfico compara o EBITDA ajustado de cada mês com o mesmo mês de 2025. Ano, trimestre e loja filtram a página inteira; o ano abre em 2026."]),
    "lojas": ("resultado e margem de cada loja", [
        "A tabela mostra receita líquida, variação, margem bruta e EBITDA ajustado por loja, com total da rede.",
        "As barras ordenam as lojas pela margem EBITDA ajustada: a loja reformada e a do aluguel em dobro aparecem no trimestre em que o item caiu."]),
    "lancamentos": ("de onde vem cada número", [
        "Todos os lançamentos do período, com conta, histórico e documento. O cartão soma o que estiver filtrado.",
        "O filtro de tipo isola os itens não recorrentes que saem do EBITDA ajustado: a reforma da L04 e o boleto da L07 lançado duas vezes."]),
}
DESCR_TABELA = {"fato_lancamento": "lançamento contábil por competência, loja e conta", "dim_calendario": "dia, mês, trimestre e ano (tabela de datas)",
                "dim_loja": "loja, tipo, área e data de abertura", "dim_conta": "plano de contas e grupo da DRE",
                "Linhas DRE": "ordem e nome das 12 linhas da DRE (Power Query)", "Medidas": "tabela só de medidas"}


def pagina(conf, n_vis):
    """index.html do caso para o portfólio: planta das páginas, modelo, medidas e conferência."""
    pags = []
    for p, titulo, visuais in paginas():
        vs = []
        for v in visuais:
            vis = v["visual"]
            tit = vis["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"].strip("'")
            if vis["visualType"] == "textbox":
                tit = vis["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"][0]["value"]
                tit = tit if len(tit) < 60 else tit[:57] + "…"
            campos = [pr.get("displayName", pr["nativeQueryRef"]) for papel in vis.get("query", {}).get("queryState", {}).values()
                      for pr in papel["projections"]]
            if vis["visualType"] in ("slicer", "card"):
                campos = []
            pos = v["position"]
            item = {"tipo": vis["visualType"], "titulo": tit, "x": pos["x"], "y": pos["y"], "w": pos["width"], "h": pos["height"], "campos": campos}
            if v["name"] == "dre_matriz":  # as linhas reais da matriz
                item["linhas"] = [nome for _, nome, _ in LINHAS_DRE]
            if v["name"] == "lojas_tabela":
                item["linhas"] = [l.split(";")[0] + " · " + l.split(";")[1] for l in
                                  (AQUI / "dados" / "dim_loja.csv").read_text(encoding="utf-8-sig").splitlines()[1:]]
            vs.append(item)
        pags.append({"nome": p, "titulo": titulo, "resumo": TEXTOS[p][0], "textos": TEXTOS[p][1], "visuais": vs})
    linhas = {t: sum(1 for _ in open(AQUI / "dados" / (t + ".csv"), encoding="utf-8-sig")) - 1 for t in TABELAS}
    linhas.update({"Linhas DRE": len(LINHAS_DRE), "Medidas": 0})
    dados = {"n_medidas": len(MEDIDAS), "n_tabelas": 6, "n_visuais": n_vis, "paginas": pags,
             "tabelas": [{"nome": n, "descr": DESCR_TABELA[n], "linhas": "{:,}".format(l).replace(",", ".")} for n, l in linhas.items()],
             "medidas": [{"pasta": pasta, "nome": n, "expr": e} for pasta, n, e, _ in MEDIDAS], "conf": conf,
             "pasta_github": "https://github.com/Bruno03j/portfolio/tree/main/casos/06-powerbi"}
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (AQUI / "pagina.src.html").read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
    (AQUI / "index.html").write_text(html, encoding="utf-8")


def main():
    # 1. dados: cópia das 4 tabelas da base
    (AQUI / "dados").mkdir(exist_ok=True)
    for t in TABELAS:
        shutil.copy(RAIZ / "dados" / (t + ".csv"), AQUI / "dados" / (t + ".csv"))
    # 2. projeto
    for p in [AQUI / (NOME + ".SemanticModel"), AQUI / (NOME + ".Report")]:
        if p.exists():
            shutil.rmtree(p)
    gravar(AQUI / (NOME + ".pbip"), {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                     "artifacts": [{"report": {"path": NOME + ".Report"}}], "settings": {"enableAutoRecovery": True}})
    sm = AQUI / (NOME + ".SemanticModel")
    gravar(sm / ".platform", plataforma("SemanticModel", "Arvoredo Moda · DRE"))
    gravar(sm / "definition.pbism", {"version": "4.2", "settings": {"qnaEnabled": False}})
    gravar(sm / "model.bim", modelo())
    n_vis = relatorio(AQUI / (NOME + ".Report"))
    # 3. medidas para leitura
    (AQUI / "medidas.dax").write_text("".join("-- %s\n[%s] =\n%s\n\n" % (pasta, n, e) for pasta, n, e, _ in MEDIDAS), encoding="utf-8")
    # 4. números esperados
    br = lambda c: ("R$ " + "{:,.0f}".format(c / 100).replace(",", "."))
    pc = lambda x: ("{:+.1f}%".format(100 * x)).replace(".", ",")
    pp = lambda x: ("{:.1f}%".format(100 * x)).replace(".", ",")
    tab = ["| Período | Receita líquida | Var. % | Margem bruta | EBITDA reportado | Não recorrentes | EBITDA ajustado | Margem EBITDA aj. | Mesmas lojas |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    conf = []
    for nome, rl, v, mb, eb, nr, ea, mea, sss in esperados():
        tab.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (nome, br(rl), pc(v), pp(mb), br(eb), br(nr), br(ea), pp(mea), pc(sss)))
        conf.append({"periodo": nome, "rl": br(rl), "var": pc(v), "mb": pp(mb), "ebitda": br(eb), "ebitda_aj": br(ea), "mea": pp(mea), "sss": pc(sss)})
    pagina(conf, n_vis)
    (AQUI / "numeros_esperados.md").write_text(
        "# Números esperados no Power BI\n\nCalculados em SQL sobre a mesma base (seed 2026). Com a segmentação de ano em 2026, "
        "o relatório tem de mostrar exatamente estes valores (arredondados).\n\n" + "\n".join(tab) + "\n\n"
        "Os trimestres batem com o caso 05 (release de resultados), que usa as mesmas regras.\n", encoding="utf-8")
    print("PBIP gravado: %d tabelas, %d medidas, %d páginas, %d visuais" % (6, len(MEDIDAS), 3, n_vis))
    print((AQUI / "numeros_esperados.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
