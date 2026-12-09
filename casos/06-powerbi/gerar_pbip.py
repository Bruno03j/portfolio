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
BOM, RUIM = "#127A3A", "#C42B1C"  # também no bloco de design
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
    ("6 Apresentação", "Período",
     "-- texto do período filtrado: \"2026\" ou \"1º tri de 2026\"\n"
     "VAR a = MAX ( dim_calendario[ano] )\n"
     "VAR t = IF ( ISFILTERED ( dim_calendario[Trimestre] ) && HASONEVALUE ( dim_calendario[Trimestre] ), SELECTEDVALUE ( dim_calendario[Trimestre] ) & \" de \" )\n"
     "RETURN t & a", None),
    ("6 Apresentação", "Período AA",
     "VAR a = MAX ( dim_calendario[ano] ) - 1\n"
     "VAR t = IF ( ISFILTERED ( dim_calendario[Trimestre] ) && HASONEVALUE ( dim_calendario[Trimestre] ), SELECTEDVALUE ( dim_calendario[Trimestre] ) & \" de \" )\n"
     "RETURN t & a", None),
    ("3 Ano anterior", "EBITDA ajustado Var %",
     "VAR aa = [EBITDA ajustado AA]\nRETURN IF ( NOT ISBLANK ( aa ) && aa <> 0, DIVIDE ( [EBITDA ajustado] - aa, ABS ( aa ) ) )", VAR),
    ("3 Ano anterior", "Margem EBITDA ajustada AA %", "DIVIDE ( [EBITDA ajustado AA], [Receita líquida AA] )", PCT),
    ("2 DRE", "Não recorrentes somados", "-- custo não recorrente, com sinal positivo: é o que volta ao EBITDA ajustado\n- [Não recorrentes]", REAL),
    ("1 Base", "Lançamentos (qtd)", "COUNTROWS ( fato_lancamento )", "#,0"),
    ("6 Apresentação", "Receita líquida comparação",
     "VAR v = [Receita líquida Var %]\nRETURN IF ( ISBLANK ( v ), \"sem ano anterior\", FORMAT ( v, \"▲ 0.0%;▼ 0.0%\" ) & \" sobre \" & [Período AA] )", None),
    ("6 Apresentação", "Receita líquida cor", "IF ( [Receita líquida Var %] < 0, \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "Margem bruta comparação",
     "VAR aa = [Margem bruta AA %]\nRETURN IF ( ISBLANK ( aa ), \"sem ano anterior\", FORMAT ( ( [Margem bruta %] - aa ) * 100, \"▲ 0.0;▼ 0.0\" ) & \" p.p. sobre \" & [Período AA] )", None),
    ("6 Apresentação", "Margem bruta cor", "IF ( [Margem bruta %] < [Margem bruta AA %], \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "Margem EBITDA comparação",
     "VAR aa = [Margem EBITDA ajustada AA %]\nRETURN IF ( ISBLANK ( aa ), \"sem ano anterior\", FORMAT ( ( [Margem EBITDA ajustada %] - aa ) * 100, \"▲ 0.0;▼ 0.0\" ) & \" p.p. sobre \" & [Período AA] )", None),
    ("6 Apresentação", "Margem EBITDA cor", "IF ( [Margem EBITDA ajustada %] < [Margem EBITDA ajustada AA %], \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "EBITDA ajustado comparação",
     "VAR v = [EBITDA ajustado Var %]\nRETURN IF ( ISBLANK ( v ), \"sem ano anterior\", FORMAT ( v, \"▲ 0.0%;▼ 0.0%\" ) & \" sobre \" & [Período AA] )", None),
    ("6 Apresentação", "EBITDA ajustado cor", "IF ( [EBITDA ajustado Var %] < 0, \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "Mesmas lojas comparação", "\"lojas com 1 ano ou mais\"", None),
    ("6 Apresentação", "Mesmas lojas cor", "IF ( [Vendas mesmas lojas %] < 0, \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "Não recorrentes comparação",
     "FORMAT ( CALCULATE ( COUNTROWS ( fato_lancamento ), fato_lancamento[nao_recorrente] = TRUE () ), \"0\" ) & \" lançamentos somados de volta\"", None),
    ("6 Apresentação", "Lançamentos comparação", "\"soma do que está filtrado (R$)\"", None),
    ("6 Apresentação", "Lançamentos qtd comparação", "\"linhas na tabela abaixo\"", None),
    ("6 Apresentação", "DRE Var cor", "IF ( [DRE Var %] < 0, \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("6 Apresentação", "Valor cor", "IF ( [Valor] < 0, \"" + RUIM + "\", \"" + BOM + "\" )", None),
    ("7 Dica", "Participação na receita %", "DIVIDE ( [Receita líquida], CALCULATE ( [Receita líquida], ALL ( dim_loja ) ) )", PCT),
    ("7 Dica", "Participação comparação", "\"da receita da rede\"", None),
    ("7 Dica", "Dica loja",
     "COALESCE ( SELECTEDVALUE ( dim_loja[Loja] ), \"Rede toda\" ) & \" · \" & [Período] & \" x \" & [Período AA]", None),
    ("7 Dica", "Dica mês",
     "VAR m = SELECTEDVALUE ( dim_calendario[Mês] )\nVAR a = MAX ( dim_calendario[ano] )\n"
     "RETURN IF ( ISBLANK ( m ), [Período] & \" x \" & [Período AA], m & \"/\" & a & \" x \" & m & \"/\" & ( a - 1 ) )", None),
    ("6 Apresentação", "Título DRE", "\"DRE de \" & [Período] & \" contra \" & [Período AA] & \" (R$)\"", None),
    ("6 Apresentação", "Título EBITDA mês",
     "VAR v = [EBITDA ajustado Var %]\nRETURN \"EBITDA ajustado por mês\" & IF ( NOT ISBLANK ( v ), \": \" & FORMAT ( v, \"▲ 0.0%;▼ 0.0%\" ) & \" sobre \" & [Período AA] )", None),
    ("6 Apresentação", "Título lojas", "\"Resultado de cada loja em \" & [Período] & \" (R$)\"", None),
    ("6 Apresentação", "Título margem lojas", "\"Margem EBITDA ajustada por loja · rede: \" & FORMAT ( [Margem EBITDA ajustada %], \"0.0%\" )", None),
    ("6 Apresentação", "Título lançamentos", "FORMAT ( [Lançamentos (qtd)], \"#,0\" ) & \" lançamentos em \" & [Período] & \", do maior custo para a maior receita\"", None),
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
         "measures": [{"name": n, "expression": e, **({"formatString": f} if f else {}), "displayFolder": pasta, "lineageTag": guid("med", n)}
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
    p = proj("Medidas", prop, True, nome)
    p["active"] = True  # sem isto a tabela simples (tableEx) não mostra a coluna da medida
    return p


# ---------------------------------------------------------------- design (redesenho de 08/12/2026)
# Skill powerbi-design-framework (variante A, modo IBCS adaptado) + dashboard-design:
# - faixa azul-marinho no topo com título, período e navegação entre páginas;
# - grade de 8 px: margem 16, cartões e segmentações numa linha (y 80, altura 88), corpo y 184 a 672, rodapé y 680;
# - fundo azulado, blocos brancos com contorno fino e canto 8, sem sombra;
# - cor por significado: realizado azul forte, ano anterior azul claro (regra do usuário: sem cinza),
#   melhor verde e pior vermelho, sempre com ▲ ▼ junto (não depende só da cor);
# - todo número grande responde "comparado com o quê?" na linha de baixo do cartão.
NAVY, FUNDO, BORDA, CLARO = "#0B1B4D", "#F2F5FD", "#D3DCF7", "#C9D4FA"
AC, AA, BOM, RUIM, FAIXA_TAB = "#1D3AA8", "#9DB0EE", "#127A3A", "#C42B1C", "#E8EDFC"
X0, LARG = 16, 1248
LINHA_Y, LINHA_H = 80, 88
CORPO_Y, CORPO_H = 184, 488
RODAPE_Y, RODAPE_H = 680, 32


def medida_expr(prop):
    return {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": "Medidas"}}, "Property": prop}}}


def cor_m(prop):
    """cor vinda de uma medida que devolve '#RRGGBB'"""
    return {"solid": {"color": medida_expr(prop)}}


def moldura(titulo, tam=13):
    """titulo: texto fixo, ('M', medida) para título que muda com o filtro, ou None"""
    texto_t = medida_expr(titulo[1]) if isinstance(titulo, tuple) else lit("'%s'" % (titulo or "").replace("'", "''"))
    return {"title": [{"properties": {"show": lit("true" if titulo else "false"), "text": texto_t, "bold": lit("true"),
                                      "fontSize": lit("%dD" % tam), "fontFamily": lit("'%s'" % FONTE), "fontColor": cor(NAVY)}}],
            "subTitle": [{"properties": {"show": lit("false")}}],
            "background": [{"properties": {"show": lit("true"), "color": cor("#FFFFFF"), "transparency": lit("0D")}}],
            "border": [{"properties": {"show": lit("true"), "color": cor(BORDA), "radius": lit("8D"), "width": lit("1D")}}],
            "dropShadow": [{"properties": {"show": lit("false")}}],
            "padding": [{"properties": {"top": lit("8D"), "bottom": lit("8D"), "left": lit("12D"), "right": lit("12D")}}],
            "visualHeader": [{"properties": {"show": lit("false")}}]}


def visual(nome, tipo, x, y, w, h, papeis=None, objetos=None, titulo=None, ordem=None, filtro=None, tam_titulo=13, z=0):
    v = {"visualType": tipo, "drillFilterOtherVisuals": True, "visualContainerObjects": moldura(titulo, tam_titulo)}
    if papeis:
        v["query"] = {"queryState": {k: {"projections": p} for k, p in papeis.items()}}
        if ordem:
            v["query"]["sortDefinition"] = {"sort": [{"field": ordem[0], "direction": ordem[1]}], "isDefaultSort": True}
    if objetos:
        v["objects"] = objetos
    return {"$schema": V_VISUAL, "name": nome, "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
            "visual": v}


def sem_moldura(v):
    vco = v["visual"]["visualContainerObjects"]
    vco["background"] = [{"properties": {"show": lit("false")}}]
    vco["border"] = [{"properties": {"show": lit("false")}}]
    vco["padding"] = [{"properties": {"top": lit("0D"), "bottom": lit("0D"), "left": lit("0D"), "right": lit("0D")}}]
    return v


def texto(nome, x, y, w, h, linhas, alinhar="left", fundo=None, z=0):
    """linhas: [(texto, tamanho_pt, negrito, cor)]"""
    par = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": FONTE, "fontSize": "%dpt" % s, "color": c,
                                                     **({"fontWeight": "bold"} if b else {})}}],
            "horizontalTextAlignment": alinhar} for t, s, b, c in linhas]
    v = sem_moldura(visual(nome, "textbox", x, y, w, h, z=z))
    if fundo:
        v["visual"]["visualContainerObjects"]["background"] = [{"properties": {"show": lit("true"), "color": cor(fundo),
                                                                                "transparency": lit("0D")}}]
        v["visual"]["visualContainerObjects"]["padding"] = [{"properties": {"top": lit("4D"), "left": lit("16D"),
                                                                             "right": lit("16D"), "bottom": lit("0D")}}]
    v["visual"]["objects"] = {"general": [{"properties": {"paragraphs": par}}]}
    return v


def faixa(p, titulo, sub, largura_nav=0):
    """faixa azul-marinho de 64 px: título, uma linha de contexto e o navegador de páginas à direita"""
    # fundo, título e subtítulo em três caixas: numa caixa só o texto passa da altura e o Power BI põe barra de rolagem
    vs = [texto(p + "_faixa", 0, 0, 1280, 64, [(" ", 8, False, NAVY)], fundo=NAVY),
          texto(p + "_titulo", 16, 8, 800, 32, [(titulo, 18, True, "#FFFFFF")], z=1),
          texto(p + "_sub", 16, 40, 800, 24, [(sub, 11, False, CLARO)], z=2)]
    if largura_nav:
        cor_txt = lambda c, sel: {"properties": {"fontColor": cor(c), "fontSize": lit("11D"), "fontFamily": lit("'%s'" % FONTE),
                                                 "bold": lit("true")}, "selector": {"id": sel}}
        nav = visual(p + "_nav", "pageNavigator", 1248 - largura_nav, 16, largura_nav, 32, z=3,
                     objetos={"fill": [{"properties": {"show": lit("true"), "fillColor": cor(NAVY), "transparency": lit("0D")},
                                        "selector": {"id": "default"}},
                                       {"properties": {"show": lit("true"), "fillColor": cor("#1A2E6E"), "transparency": lit("0D")},
                                        "selector": {"id": "hover"}},
                                       {"properties": {"show": lit("true"), "fillColor": cor(COBALTO), "transparency": lit("0D")},
                                        "selector": {"id": "selected"}}],
                              "text": [cor_txt(CLARO, "default"), cor_txt("#FFFFFF", "hover"), cor_txt("#FFFFFF", "selected")],
                              "outline": [{"properties": {"show": lit("false")}}],
                              "shape": [{"properties": {"tileShape": lit("'rectangleRounded'"), "roundEdge": lit("6L")}}]})
        vs.append(sem_moldura(nav))
    return vs


def rodape(p, s):
    return texto(p + "_fonte", X0, RODAPE_Y, LARG, RODAPE_H, [(s, 10, False, NAVY)])


def bloco_branco(v):
    """caixa de texto com fundo branco e borda: o fundo de um cartão"""
    vco = v["visual"]["visualContainerObjects"]
    vco["background"] = [{"properties": {"show": lit("true"), "color": cor("#FFFFFF"), "transparency": lit("0D")}}]
    vco["border"] = [{"properties": {"show": lit("true"), "color": cor(BORDA), "radius": lit("8D"), "width": lit("1D")}}]
    vco["padding"] = [{"properties": {"top": lit("8D"), "left": lit("8D"), "right": lit("8D"), "bottom": lit("0D")}}]
    return v


# ---------------------------------------------------------------- dica ao passar o mouse (tooltip)
DICA_W, DICA_H = 320, 240


def com_dica(v, pagina):
    """ao passar o mouse, o visual mostra a página de dica `pagina` filtrada pelo ponto"""
    v["visual"]["visualContainerObjects"]["visualTooltip"] = [{"properties": {
        "show": lit("true"), "type": lit("'ReportPage'"), "section": lit("'%s'" % pagina)}}]
    return v


def com_campos(v, *pares):
    """números a mais na dica padrão: pares (medida, nome mostrado)"""
    v["visual"]["query"]["queryState"]["Tooltips"] = {"projections": [M(m, n) for m, n in pares]}
    return v


def dica(p, medida_titulo, itens):
    """página de dica 320x240: faixa azul-marinho com o ponto (medida_titulo) e 4 números em grade 2x2.
    itens: [(medida, rótulo, medida_de_contexto, medida_de_cor ou None)]"""
    tit = sem_moldura(visual(p + "_tit", "card", 0, 0, DICA_W, 48, {"Values": [M(medida_titulo, "Ponto")]},
                             {"labels": [{"properties": {"fontSize": lit("13D"), "color": cor("#FFFFFF"), "fontFamily": lit("'Segoe UI Semibold'")}}],
                              "categoryLabels": [{"properties": {"show": lit("false")}}]}))
    tit["visual"]["visualContainerObjects"]["background"] = [{"properties": {"show": lit("true"), "color": cor(NAVY), "transparency": lit("0D")}}]
    vs = [tit]
    for i, (m, rot, ctx, cc) in enumerate(itens):
        x, y, w = 8 + (i % 2) * 160, 56 + (i // 2) * 88, 144  # grade de 8 px
        vs.append(bloco_branco(texto("%s_b%d" % (p, i), x, y, w, 80, [(rot, 10, True, NAVY)], alinhar="center", z=10 + i)))
        vs.append(sem_moldura(visual("%s_v%d" % (p, i), "card", x, y + 24, w, 32, {"Values": [M(m, rot)]},
                                     {"labels": [{"properties": {"fontSize": lit("16D"), "color": cor(NAVY), "labelDisplayUnits": lit("0D"),
                                                                 "labelPrecision": lit("1L"), "fontFamily": lit("'Segoe UI Semibold'")}}],
                                      "categoryLabels": [{"properties": {"show": lit("false")}}]}, z=100 + i)))
        vs.append(sem_moldura(visual("%s_c%d" % (p, i), "card", x, y + 56, w, 24, {"Values": [M(ctx, rot + ": contexto")]},
                                     {"labels": [{"properties": {"fontSize": lit("10D"), "fontFamily": lit("'%s'" % FONTE),
                                                                 "color": cor_m(cc) if cc else cor(NAVY)}}],
                                      "categoryLabels": [{"properties": {"show": lit("false")}}]}, z=200 + i)))
    return vs


def gravar_dicas(d, dicas):
    """páginas de dica: escondidas, tamanho real, tipo Tooltip"""
    for p, nome, visuais in dicas:
        gravar(d / "pages" / p / "page.json", {"$schema": V_PAGINA, "name": p, "displayName": nome, "displayOption": "ActualSize",
                                                "height": DICA_H, "width": DICA_W, "type": "Tooltip", "visibility": "HiddenInViewMode",
                                                "objects": {"background": [{"properties": {"color": cor(FUNDO), "transparency": lit("0D")}}]}})
        for v in visuais:
            gravar(d / "pages" / p / "visuals" / v["name"] / "visual.json", v)


# estilo da dica padrão no tema: letra maior, tinta azul-marinho, fundo branco
DICA_TEMA = {"visualTooltip": [{"fontSize": 12, "fontFamily": FONTE, "titleFontColor": {"solid": {"color": "#0B1B4D"}},
                                "valueFontColor": {"solid": {"color": "#0B1B4D"}}, "background": {"solid": {"color": "#FFFFFF"}}}]}


def kpi(nome, x, w, medida, rotulo, contexto, cor_contexto=None):
    """cartão em três linhas: nome, valor grande e a comparação ("comparado com o quê?").
    Fundo branco num texto (o bloco), valor e comparação em dois cartões transparentes por cima."""
    bloco = bloco_branco(texto(nome + "_bloco", x, LINHA_Y, w, LINHA_H, [(rotulo, 11, True, NAVY)], alinhar="center", z=0))
    valor = sem_moldura(visual(nome, "card", x + 8, LINHA_Y + 24, w - 16, 40, {"Values": [M(medida, rotulo)]},
                               {"labels": [{"properties": {"fontSize": lit("20D"), "color": cor(NAVY), "labelDisplayUnits": lit("0D"),
                                                           "labelPrecision": lit("1L"), "fontFamily": lit("'Segoe UI Semibold'")}}],
                                "categoryLabels": [{"properties": {"show": lit("false")}}]}, z=1000))
    comp = sem_moldura(visual(nome + "_comp", "card", x + 8, LINHA_Y + 64, w - 16, 24, {"Values": [M(contexto, rotulo + ": comparação")]},
                              {"labels": [{"properties": {"fontSize": lit("10D"), "fontFamily": lit("'%s'" % FONTE),
                                                          "color": cor_m(cor_contexto) if cor_contexto else cor(NAVY)}}],
                               "categoryLabels": [{"properties": {"show": lit("false")}}]}, z=2000))
    return [bloco, valor, comp]


def segmentacao(nome, x, y, w, h, entidade, prop, titulo, unico=False, padrao=None):
    obj = {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
           "selection": [{"properties": {"singleSelect": lit("true" if unico else "false")}}],
           "items": [{"properties": {"fontSize": lit("12D"), "fontColor": cor(NAVY)}}]}
    if padrao is not None:  # seleção inicial gravada na segmentação
        obj["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2, "From": [{"Name": "t", "Entity": entidade, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop}}],
                                             "Values": [[{"Literal": {"Value": padrao}}]]}}}]}}}}]
    return visual(nome, "slicer", x, y, w, h, {"Values": [proj(entidade, prop, nome=titulo)]}, obj, titulo, tam_titulo=11)


def filtro(nome, x, w, entidade, prop, titulo, unico=False, padrao=None):
    return segmentacao(nome, x, LINHA_Y, w, LINHA_H, entidade, prop, titulo, unico, padrao)


def tabela_fmt(tam="11D", cab=True):
    o = {"grid": [{"properties": {"textSize": lit(tam), "gridVertical": lit("false"), "gridHorizontal": lit("true"),
                                  "gridHorizontalColor": cor(FAIXA_TAB), "rowPadding": lit("4D")}}],
         "rowHeaders": [{"properties": {"fontSize": lit(tam), "fontColor": cor(NAVY)}}],
         "columnHeaders": [{"properties": {"fontSize": lit(tam), "fontColor": cor(NAVY), "backColor": cor(FAIXA_TAB),
                                           "bold": lit("true"), "wordWrap": lit("true")}}],
         "values": [{"properties": {"fontSize": lit(tam), "fontColorPrimary": cor(NAVY), "backColorPrimary": cor("#FFFFFF"),
                                    "backColorSecondary": cor("#FFFFFF")}}]}
    return o


def cor_coluna(medida_valor, medida_cor):
    """fonte da coluna medida_valor colorida linha a linha pela medida medida_cor"""
    return {"properties": {"fontColor": cor_m(medida_cor)},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "Medidas." + medida_valor}}


def series(*pares, largura=3):
    """cor (e traço) de cada série de um gráfico: pares (medida, cor, tracejado)"""
    o = {"dataPoint": [{"properties": {"fill": cor(c)}, "selector": {"metadata": "Medidas." + m}} for m, c, _ in pares],
         "lineStyles": [{"properties": {"strokeWidth": lit("%dD" % largura)}}] +
                       [{"properties": {"lineStyle": lit("'dashed'")}, "selector": {"metadata": "Medidas." + m}} for m, _, t in pares if t]}
    return o


def eixos(tam="11D", legenda=True):
    o = {"categoryAxis": [{"properties": {"fontSize": lit(tam), "labelColor": cor(NAVY), "showAxisTitle": lit("false")}}],
         "valueAxis": [{"properties": {"fontSize": lit(tam), "labelColor": cor(NAVY), "showAxisTitle": lit("false"),
                                       "gridlineColor": cor(FAIXA_TAB)}}]}
    if legenda:
        o["legend"] = [{"properties": {"show": lit("true"), "position": lit("'Top'"), "fontSize": lit(tam), "labelColor": cor(NAVY)}}]
    return o


# compatibilidade com o caso 07 (que importa daqui)
def cartao(nome, x, y, w, h, medida, titulo):
    return visual(nome, "card", x, y, w, h, {"Values": [M(medida, titulo)]},
                  {"labels": [{"properties": {"fontSize": lit("20D"), "color": cor(NAVY), "labelDisplayUnits": lit("0D"), "labelPrecision": lit("1L")}}],
                   "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("10D"), "color": cor(NAVY)}}]})


def paginas():
    ano = lambda p: filtro(p + "_ano", 16, 152, "dim_calendario", "ano", "Ano", True, "2026L")
    tri = lambda p: filtro(p + "_tri", 176, 152, "dim_calendario", "Trimestre", "Trimestre")
    mes_ordem = (campo("dim_calendario", "Mês"), "Ascending")
    nav = 432
    dre = [
        *faixa("dre", "DRE comparativo · Arvoredo Moda (rede fictícia, 10 lojas)",
               "Período escolhido contra o mesmo período do ano anterior · ▲ melhor e ▼ pior, também nas linhas de custo", nav),
        ano("dre"), tri("dre"), filtro("dre_loja", 336, 152, "dim_loja", "Loja", "Loja"),
        *kpi("dre_rl", 504, 184, "Receita líquida", "Receita líquida", "Receita líquida comparação", "Receita líquida cor"),
        *kpi("dre_mb", 696, 184, "Margem bruta %", "Margem bruta", "Margem bruta comparação", "Margem bruta cor"),
        *kpi("dre_eb", 888, 184, "Margem EBITDA ajustada %", "Margem EBITDA aj.", "Margem EBITDA comparação", "Margem EBITDA cor"),
        *kpi("dre_sss", 1080, 184, "Vendas mesmas lojas %", "Mesmas lojas", "Mesmas lojas comparação", "Mesmas lojas cor"),
        visual("dre_matriz", "pivotTable", 16, CORPO_Y, 720, CORPO_H,
               {"Rows": [proj("Linhas DRE", "Linha", nome="Linha da DRE")],
                "Values": [M("DRE Valor", "Período"), M("DRE Ano anterior", "Ano anterior"), M("DRE Var %", "Var. %"),
                           M("DRE % da receita líquida", "% da receita")]},
               {**tabela_fmt("13D"), "subTotals": [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}],
                "values": tabela_fmt("13D")["values"] + [cor_coluna("DRE Var %", "DRE Var cor")]},
               ("M", "Título DRE")),
        com_dica(visual("dre_mensal", "lineChart", 752, CORPO_Y, 512, CORPO_H,
               {"Category": [proj("dim_calendario", "Mês", nome="Mês")],
                "Y": [M("EBITDA ajustado", "Período escolhido"), M("EBITDA ajustado AA", "Ano anterior")]},
               {**eixos(), **series(("EBITDA ajustado", AC, False), ("EBITDA ajustado AA", AA, True))},
               ("M", "Título EBITDA mês"), ordem=mes_ordem), "dica_mes"),
        rodape("dre", "Fonte: lançamentos contábeis da base fictícia (fato_lancamento), por competência · Ajustado = sem reforma de loja e sem documento lançado em dobro · Mesmas lojas: abertas há mais de um ano."),
    ]
    lojas = [
        *faixa("lojas", "Resultado por loja · Arvoredo Moda",
               "Receita, margem e EBITDA ajustado de cada loja no período escolhido, com o total da rede", nav),
        ano("lojas"), tri("lojas"),
        *kpi("lojas_rl", 344, 224, "Receita líquida", "Receita líquida da rede", "Receita líquida comparação", "Receita líquida cor"),
        *kpi("lojas_eb", 576, 224, "EBITDA ajustado", "EBITDA ajustado", "EBITDA ajustado comparação", "EBITDA ajustado cor"),
        *kpi("lojas_meb", 808, 224, "Margem EBITDA ajustada %", "Margem EBITDA ajustada", "Margem EBITDA comparação", "Margem EBITDA cor"),
        *kpi("lojas_nr", 1040, 224, "Não recorrentes somados", "Não recorrentes", "Não recorrentes comparação"),
        com_dica(visual("lojas_tabela", "pivotTable", 16, CORPO_Y, 808, CORPO_H,
               {"Rows": [proj("dim_loja", "Loja", nome="Loja")],
                "Values": [M("Receita líquida", "Receita líquida"), M("Receita líquida Var %", "Var. %"),
                           M("EBITDA ajustado", "EBITDA ajustado"), M("Margem EBITDA ajustada %", "Margem EBITDA aj.")]},
               {**tabela_fmt("12D"), "subTotals": [{"properties": {"rowSubtotals": lit("true")}}],
                "values": tabela_fmt("12D")["values"] + [cor_coluna("Receita líquida Var %", "Receita líquida cor")]},
               ("M", "Título lojas")), "dica_loja"),
        com_dica(visual("lojas_barras", "clusteredBarChart", 840, CORPO_Y, 424, CORPO_H,
               {"Category": [proj("dim_loja", "Loja", nome="Loja")], "Y": [M("Margem EBITDA ajustada %", "Margem EBITDA ajustada")]},
               {**eixos(legenda=False), "labels": [{"properties": {"show": lit("true"), "fontSize": lit("11D"), "color": cor(NAVY), "labelPosition": lit("'OutsideEnd'")}}],
                "dataPoint": [{"properties": {"fill": cor(AC)}}]},
               ("M", "Título margem lojas"), ordem=(campo("Medidas", "Margem EBITDA ajustada %", True), "Descending")), "dica_loja"),
        rodape("lojas", "Fonte: lançamentos contábeis da base fictícia, por loja e competência · A L10 abriu em jul/25 e só entra no comparável um ano depois · Var. %: contra o mesmo período do ano anterior."),
    ]
    lanc = [
        *faixa("lanc", "Lançamentos: de onde vem cada número",
               "Todos os lançamentos do período · filtre o tipo para ver só os itens não recorrentes que saem do EBITDA ajustado", nav),
        ano("lanc"), filtro("lanc_loja", 176, 232, "dim_loja", "Loja", "Loja"),
        filtro("lanc_tipo", 416, 232, "fato_lancamento", "Tipo", "Tipo de lançamento"),
        *kpi("lanc_total", 664, 296, "Valor", "Soma dos lançamentos filtrados", "Lançamentos comparação"),
        *kpi("lanc_qtd", 968, 296, "Lançamentos (qtd)", "Lançamentos na tabela", "Lançamentos qtd comparação"),
        visual("lanc_tabela", "tableEx", 16, CORPO_Y, LARG, CORPO_H,
               {"Values": [proj("fato_lancamento", "data", nome="Data"),
                           proj("dim_loja", "Loja", nome="Loja"), proj("dim_conta", "Conta", nome="Conta"),
                           proj("fato_lancamento", "historico", nome="Histórico"), proj("fato_lancamento", "documento", nome="Documento"),
                           proj("fato_lancamento", "Tipo", nome="Tipo"), M("Valor", "Valor (R$)")]},
               {**tabela_fmt("11D"), "values": tabela_fmt("11D")["values"] + [cor_coluna("Valor", "Valor cor")],
                "total": [{"properties": {"totals": lit("false")}}]},
               ("M", "Título lançamentos"), ordem=(campo("Medidas", "Valor", True), "Ascending")),
        rodape("lanc", "Fonte: fato_lancamento da base fictícia · Não recorrente: histórico começa com Reforma, ou o mesmo documento aparece pela 2ª vez · Valor negativo = custo ou dedução."),
    ]
    return [("dre", "DRE", dre), ("lojas", "Lojas", lojas), ("lancamentos", "Lançamentos", lanc)]


def paginas_dica():
    """dicas ao passar o mouse: a loja (barras e tabela de lojas) e o mês (linha do EBITDA)"""
    loja = dica("dica_loja", "Dica loja", [
        ("Receita líquida", "Receita líquida", "Receita líquida comparação", "Receita líquida cor"),
        ("Participação na receita %", "Peso na rede", "Participação comparação", None),
        ("EBITDA ajustado", "EBITDA ajustado", "EBITDA ajustado comparação", "EBITDA ajustado cor"),
        ("Margem EBITDA ajustada %", "Margem EBITDA aj.", "Margem EBITDA comparação", "Margem EBITDA cor")])
    mes = dica("dica_mes", "Dica mês", [
        ("Receita líquida", "Receita líquida", "Receita líquida comparação", "Receita líquida cor"),
        ("Margem bruta %", "Margem bruta", "Margem bruta comparação", "Margem bruta cor"),
        ("EBITDA ajustado", "EBITDA ajustado", "EBITDA ajustado comparação", "EBITDA ajustado cor"),
        ("Margem EBITDA ajustada %", "Margem EBITDA aj.", "Margem EBITDA comparação", "Margem EBITDA cor")])
    return [("dica_loja", "Dica: loja", loja), ("dica_mes", "Dica: mês", mes)]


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
    tema = {"name": "Arvoredo", "dataColors": [AC, AA, COBALTO, BOM, RUIM, "#7A5AF8", "#0B8FA8", "#C77700"],
            "foreground": NAVY, "background": "#FFFFFF", "tableAccent": AC, "good": BOM, "bad": RUIM, "textClasses": {
                "label": {"fontFace": FONTE, "fontSize": 11, "color": NAVY}, "title": {"fontFace": FONTE, "fontSize": 13, "color": NAVY},
                "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 20, "color": NAVY}},
            "visualStyles": {"*": {"*": {"dropShadow": [{"show": False}], "visualHeader": [{"show": False}], **DICA_TEMA}}}}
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
    pags, dicas = paginas(), paginas_dica()
    gravar(d / "pages" / "pages.json", {"$schema": SCHEMA + "item/report/definition/pagesMetadata/1.1.0/schema.json",
                                         "pageOrder": [p for p, _, _ in pags + dicas], "activePageName": pags[0][0]})
    gravar_dicas(d, dicas)
    for p, nome, visuais in pags:
        gravar(d / "pages" / p / "page.json", {"$schema": V_PAGINA, "name": p, "displayName": nome, "displayOption": "FitToPage",
                                                "height": 720, "width": 1280,
                                                "objects": {"background": [{"properties": {"color": cor(FUNDO), "transparency": lit("0D")}}]}})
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
            if v["name"].endswith(("_comp", "_bloco", "_nav", "_faixa", "_sub")):  # partes do cartão e o navegador: a planta mostra o cartão inteiro
                continue
            vis = v["visual"]
            expr = vis["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]
            tit = expr["Literal"]["Value"].strip("'") if "Literal" in expr else "Título que muda com o filtro: medida [%s]" % expr["Measure"]["Property"]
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
