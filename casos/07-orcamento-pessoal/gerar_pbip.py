#!/usr/bin/env python3
"""
Gera o projeto do Power BI (PBIP) do caso 07: orçamento de pessoal da UFMT, UFMS e UFG.

    python -I gerar_pbip.py

Grava, nesta pasta:
- OrcamentoPessoal.pbip, OrcamentoPessoal.SemanticModel/ e OrcamentoPessoal.Report/;
- medidas.dax: todas as medidas, para ler sem abrir o Power BI;
- numeros_esperados.md: o que o relatório tem de mostrar (mesmos números da página e da planilha).

O Power Query lê os CSVs de dados/ direto do GitHub (acesso Anônimo). As funções que
montam os visuais vêm do caso 06 (mesmo formato PBIR, mesmos esquemas da Microsoft).
"""

import importlib.util
import json
import shutil
import sys
import uuid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import analise  # noqa: E402

_spec = importlib.util.spec_from_file_location("pbip06", AQUI.parent / "06-powerbi" / "gerar_pbip.py")
P6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P6)
lit, cor, campo, proj, M, visual, texto, cartao, segmentacao, tabela_fmt, gravar = (
    P6.lit, P6.cor, P6.campo, P6.proj, P6.M, P6.visual, P6.texto, P6.cartao, P6.segmentacao, P6.tabela_fmt, P6.gravar)
SCHEMA, V_PAGINA, TEMA_BASE, FONTE, COBALTO, TINTA = P6.SCHEMA, P6.V_PAGINA, P6.TEMA_BASE, P6.FONTE, P6.COBALTO, P6.TINTA
# design compartilhado com o caso 06 (redesenho de 08/12/2026)
faixa, rodape, kpi, filtro, eixos, series, cor_coluna, cor_m = P6.faixa, P6.rodape, P6.kpi, P6.filtro, P6.eixos, P6.series, P6.cor_coluna, P6.cor_m
dica, com_dica, com_campos, gravar_dicas, DICA_TEMA = P6.dica, P6.com_dica, P6.com_campos, P6.gravar_dicas, P6.DICA_TEMA
NAVY, FUNDO, AC, AA, BOM, RUIM, CORPO_Y = P6.NAVY, P6.FUNDO, P6.AC, P6.AA, P6.BOM, P6.RUIM, P6.CORPO_Y

NOME = "OrcamentoPessoal"
TITULO = "Orçamento de pessoal · UFMT, UFMS e UFG"
CAMINHO_GITHUB = "Bruno03j/portfolio/main/casos/07-orcamento-pessoal/dados/"
CSVS = ["orcamento_pessoal", "quadro", "aposentadorias", "universidades"]


def guid(*partes):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "orcamento-pessoal/" + "/".join(partes)))


# ---------------------------------------------------------------- Power Query (M)
def m_csv(tab, tipos, passos):
    lista = ", ".join('{"%s", %s}' % (c, t) for c, t in tipos)
    return [
        "let",
        '    Fonte = Csv.Document(Web.Contents("https://raw.githubusercontent.com/", [RelativePath = CaminhoDados & "%s.csv"]), [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),' % tab,
        "    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true]),",
        "    // o arquivo tem BOM: garante o nome da primeira coluna",
        '    Primeira = Table.RenameColumns(Cabecalho, {{Table.ColumnNames(Cabecalho){0}, "%s"}}),' % tipos[0][0],
        '    Tipos = Table.TransformColumnTypes(Primeira, {%s}, "pt-BR"),' % lista,
    ] + passos + ["in", "    Resultado"]


DATA_MES = '    Resultado = Table.AddColumn(Tipos, "data_mes", each Date.FromText([mes] & "-01"), type date)'
M_ORC = m_csv("orcamento_pessoal", [("mes", "type text"), ("universidade", "type text"), ("elemento", "type text"),
                                    ("dotacao_inicial", "Currency.Type"), ("dotacao_atualizada", "Currency.Type"),
                                    ("empenhado", "Currency.Type"), ("liquidado", "Currency.Type"), ("pago", "Currency.Type")], [DATA_MES])
M_QUADRO = m_csv("quadro", [("mes", "type text"), ("universidade", "type text"), ("servidores", "Int64.Type"), ("fonte", "type text")],
                 [DATA_MES])
M_APOS = m_csv("aposentadorias", [("retrato", "type text"), ("universidade", "type text"), ("ano_previsto", "Int64.Type"),
                                  ("cargo", "type text"), ("escolaridade_cargo", "type text"), ("aposentadorias", "Int64.Type")],
               ['    Resultado = Tipos'])
M_UNIV = m_csv("universidades", [("mes", "type text"), ("universidade", "type text"), ("servidores", "Int64.Type"),
                                 ("liquidado_pessoal", "Currency.Type"), ("liquidado_pessoal_ativos", "Currency.Type")],
               ["    // comparação: dezembro de 2025, universidades com mais de 300 servidores",
                '    Resultado = Table.SelectRows(Tipos, each [mes] = "2025-12" and [servidores] > 300 and [liquidado_pessoal_ativos] > 0)'])
M_ELEM = ["let",
          "    Fonte = #table(type table [codigo_elemento = text, Elemento = text, Grupo = text, Ordem = Int64.Type], {",
          ",\n".join('        {"%s", "%s", "%s", %d}' % (k, v, analise.GRUPO_ELEM.get(k, "Outros"), i)
                     for i, (k, v) in enumerate(analise.ELEM.items(), 1)),
          "    }),",
          "    Resultado = Fonte",
          "in", "    Resultado"]
M_UNI = ["let",
         "    Fonte = #table(type table [sigla = text, Universidade = text], {",
         ",\n".join('        {"%s", "%s"}' % (s, s + " · " + analise.NOMES[s]) for s in analise.SIGLAS),
         "    }),",
         "    Resultado = Fonte",
         "in", "    Resultado"]
M_CAL = ["let",
         "    // um dia por mês (o dia 1), de jan/2020 a dez/2026",
         "    Datas = List.Generate(() => #date(2020, 1, 1), each _ <= #date(2026, 12, 1), each Date.AddMonths(_, 1)),",
         '    Tabela = Table.FromList(Datas, Splitter.SplitByNothing(), type table [data = date]),',
         '    Ano = Table.AddColumn(Tabela, "ano", each Date.Year([data]), Int64.Type),',
         '    Mes = Table.AddColumn(Ano, "mes", each Date.Month([data]), Int64.Type),',
         '    Nome = Table.AddColumn(Mes, "Mês", each {"jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"}{[mes] - 1} & "/" & Text.End(Text.From([ano]), 2), type text),',
         '    Resultado = Table.AddColumn(Nome, "MesNum", each [ano] * 100 + [mes], Int64.Type)',
         "in", "    Resultado"]

# ---------------------------------------------------------------- medidas (DAX)
REAL, PCT, VAR, INT = '"R$" #,0', "0.0%", '"+"0.0%;"−"0.0%;0.0%', "#,0"


def ultimo(col):
    return ("-- os valores do Raio-X são acumulados no ano: vale o último mês publicado do período\n"
            "CALCULATE (\n    SUM ( %s ),\n    LASTNONBLANK ( dim_calendario[data], CALCULATE ( COUNTROWS ( orcamento_pessoal ) ) )\n)" % col)


FATIA = ("-- fatia do liquidado acumulado até o mês do último retrato dentro do ano, média dos anos com o mês e dezembro\n"
         "VAR ult = CALCULATE ( MAX ( orcamento_pessoal[data_mes] ), REMOVEFILTERS ( dim_calendario ) )\n"
         "VAR mm = MONTH ( ult )\n"
         "VAR anos =\n    ADDCOLUMNS (\n        CALCULATETABLE ( VALUES ( dim_calendario[ano] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[ano] < YEAR ( ult ) ),\n"
         '        "@mes", VAR a = dim_calendario[ano] RETURN CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[ano] = a, dim_calendario[mes] = mm ),\n'
         '        "@dez", VAR a = dim_calendario[ano] RETURN CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[ano] = a, dim_calendario[mes] = 12 )\n'
         "    )\nRETURN\n    AVERAGEX ( FILTER ( anos, [@mes] > 0 && [@dez] > 0 ), DIVIDE ( [@mes], [@dez] ) )")
MEDIDAS = [
    ("1 Execução", "Dotação inicial", ultimo("orcamento_pessoal[dotacao_inicial]"), REAL),
    ("1 Execução", "Dotação atualizada", ultimo("orcamento_pessoal[dotacao_atualizada]"), REAL),
    ("1 Execução", "Empenhado", ultimo("orcamento_pessoal[empenhado]"), REAL),
    ("1 Execução", "Liquidado acumulado", ultimo("orcamento_pessoal[liquidado]"), REAL),
    ("1 Execução", "Pago", ultimo("orcamento_pessoal[pago]"), REAL),
    ("1 Execução", "% empenhado", "DIVIDE ( [Empenhado], [Dotação atualizada] )", PCT),
    ("1 Execução", "% liquidado", "DIVIDE ( [Liquidado acumulado], [Dotação atualizada] )", PCT),
    ("1 Execução", "Liquidado no mês",
     "-- diferença para o mês anterior; vazio quando o mês anterior não foi publicado\n"
     "VAR m = MAX ( dim_calendario[data] )\n"
     "VAR atual = CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = m )\n"
     "VAR temAnt = CALCULATE ( COUNTROWS ( orcamento_pessoal ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = EDATE ( m, -1 ) ) > 0\n"
     "VAR ant = CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = EDATE ( m, -1 ) )\n"
     "RETURN\n    IF ( HASONEVALUE ( dim_calendario[MesNum] ) && NOT ISBLANK ( atual ), IF ( MONTH ( m ) = 1, atual, IF ( temAnt, atual - ant ) ) )", REAL),
    ("2 Projeção", "Fatia média do mês", "AVERAGEX ( VALUES ( dim_universidade[sigla] ), CALCULATE ( " + FATIA.replace("\n", "\n    ") + " ) )", "0.00%"),
    ("2 Projeção", "Projeção do ano",
     "-- liquidado até o último retrato / fatia média, universidade a universidade\n"
     "VAR ult = CALCULATE ( MAX ( orcamento_pessoal[data_mes] ), REMOVEFILTERS ( dim_calendario ) )\n"
     "RETURN\n    SUMX (\n        VALUES ( dim_universidade[sigla] ),\n"
     "        DIVIDE (\n            CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = ult ),\n"
     "            [Fatia média do mês]\n        )\n    )", REAL),
    ("2 Projeção", "Dotação do último retrato",
     "VAR ult = CALCULATE ( MAX ( orcamento_pessoal[data_mes] ), REMOVEFILTERS ( dim_calendario ) )\n"
     "RETURN CALCULATE ( SUM ( orcamento_pessoal[dotacao_atualizada] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = ult )", REAL),
    ("2 Projeção", "Sobra projetada", "[Dotação do último retrato] - [Projeção do ano]", REAL),
    ("2 Projeção", "Crescimento projetado",
     "VAR ult = CALCULATE ( MAX ( orcamento_pessoal[data_mes] ), REMOVEFILTERS ( dim_calendario ) )\n"
     "VAR dezAnterior = CALCULATE ( SUM ( orcamento_pessoal[liquidado] ), REMOVEFILTERS ( dim_calendario ), dim_calendario[data] = DATE ( YEAR ( ult ) - 1, 12, 1 ) )\n"
     "RETURN DIVIDE ( [Projeção do ano], dezAnterior ) - 1", VAR),
    ("3 Quadro", "Servidores",
     "-- quadro do último mês publicado do período\n"
     "CALCULATE ( SUM ( quadro[servidores] ), LASTNONBLANK ( dim_calendario[data], CALCULATE ( COUNTROWS ( quadro ) ) ) )", INT),
    ("3 Quadro", "Servidores no fim do ano anterior",
     "VAR a = MAX ( dim_calendario[ano] ) - 1\n"
     "RETURN CALCULATE ( [Servidores], REMOVEFILTERS ( dim_calendario ), dim_calendario[ano] = a )", INT),
    ("3 Quadro", "Variação do quadro", "[Servidores] - [Servidores no fim do ano anterior]", '+#,0;−#,0;0'),
    ("3 Quadro", "Aposentadorias previstas", "SUM ( aposentadorias[aposentadorias] )", INT),
    ("4 Comparação", "Servidores ativos (comparação)", "SUM ( universidades[servidores] )", INT),
    ("4 Comparação", "Custo por servidor ativo",
     "-- liquidado do pessoal ativo (elementos 4, 11, 13 e 16) em 2025 / servidores em dez/2025\n"
     "DIVIDE ( SUM ( universidades[liquidado_pessoal_ativos] ), SUM ( universidades[servidores] ) )", REAL),
    ("4 Comparação", "Custo por servidor da universidade",
     "-- a universidade escolhida na segmentação (a tabela de comparação não tem relação com dim_universidade)\n"
     "VAR s = SELECTEDVALUE ( dim_universidade[sigla] )\n"
     "RETURN IF ( NOT ISBLANK ( s ), CALCULATE ( [Custo por servidor ativo], universidades[universidade] = s ) )", REAL),
    ("4 Comparação", "Posição da universidade",
     "VAR c = [Custo por servidor da universidade]\n"
     "RETURN IF ( NOT ISBLANK ( c ), COUNTROWS ( FILTER ( ALL ( universidades[universidade] ), [Custo por servidor ativo] > c ) ) + 1 )", '0"º"'),
    ("5 Apresentação", "Dotação comparação",
     "VAR i = [Dotação inicial]\nRETURN IF ( i > 0, FORMAT ( DIVIDE ( [Dotação atualizada], i ) - 1, \"▲ 0.0%;▼ 0.0%;0.0%\" ) & \" sobre a inicial\" )", None),
    ("5 Apresentação", "Empenhado comparação", "\"R$ \" & FORMAT ( [Empenhado] / 1000000, \"#,0.0\" ) & \" mi empenhados\"", None),
    ("5 Apresentação", "Liquidado comparação",
     "\"R$ \" & FORMAT ( [Liquidado acumulado] / 1000000, \"#,0.0\" ) & \" mi até \" & FORMAT ( MAX ( orcamento_pessoal[data_mes] ), \"mmm/yy\" )", None),
    ("5 Apresentação", "Projeção comparação",
     "VAR c = [Crescimento projetado]\nRETURN IF ( NOT ISBLANK ( c ), FORMAT ( c, \"▲ 0.0%;▼ 0.0%\" ) & \" sobre \" & ( MAX ( dim_calendario[ano] ) - 1 ) )", None),
    ("5 Apresentação", "Sobra comparação",
     "FORMAT ( DIVIDE ( [Sobra projetada], [Dotação do último retrato] ), \"0.0%\" ) & \" da dotação\" & IF ( [Sobra projetada] < 0, \" (falta)\" )", None),
    ("5 Apresentação", "Sobra cor", "IF ( [Sobra projetada] < 0, \"%s\", \"%s\" )" % (P6.RUIM, P6.BOM), None),
    ("5 Apresentação", "Servidores comparação",
     "FORMAT ( [Variação do quadro], \"+#,0;−#,0;0\" ) & \" sobre dez/\" & RIGHT ( MAX ( dim_calendario[ano] ) - 1, 2 )", None),
    ("5 Apresentação", "Aposentadorias comparação", "FORMAT ( DIVIDE ( [Aposentadorias previstas], [Servidores] ), \"0.0%\" ) & \" do quadro atual\"", None),
    ("5 Apresentação", "Custo comparação",
     "\"média das 66: \" & FORMAT ( CALCULATE ( [Custo por servidor ativo], ALL ( universidades ) ), \"R$ #,0\" )", None),
    ("5 Apresentação", "Posição comparação", "\"de \" & COUNTROWS ( ALL ( universidades[universidade] ) ) & \" · 1º = maior custo\"", None),
    ("5 Apresentação", "Cor linha universidade",
     "IF ( SELECTEDVALUE ( universidades[universidade] ) = SELECTEDVALUE ( dim_universidade[sigla] ), \"#DCE4FF\", \"#FFFFFF\" )", None),
    ("5 Apresentação", "Título acumulado",
     "\"Acumulado em \" & MAX ( dim_calendario[ano] ) & \": liquidado \" & FORMAT ( [% liquidado], \"0%\" ) & \" da dotação\"", None),
    ("5 Apresentação", "Título comparação",
     "VAR s = SELECTEDVALUE ( dim_universidade[sigla] )\nVAR p = [Posição da universidade]\n"
     "RETURN \"Custo do pessoal ativo por servidor em 2025\" & IF ( NOT ISBLANK ( p ), \": \" & s & \" em \" & p & \"º de \" & COUNTROWS ( ALL ( universidades[universidade] ) ) )", None),
    ("6 Dica", "Participação no liquidado %",
     "DIVIDE ( [Liquidado acumulado], CALCULATE ( [Liquidado acumulado], ALL ( dim_elemento ) ) )", PCT),
    ("6 Dica", "Participação comparação", "\"do liquidado total\"", None),
    ("6 Dica", "Empenhado dica", "\"R$ \" & FORMAT ( [Empenhado] / 1000000, \"#,0\" ) & \" mi\"", None),
    ("6 Dica", "Liquidado dica",
     "\"R$ \" & FORMAT ( [Liquidado acumulado] / 1000000, \"#,0\" ) & \" mi até \" & FORMAT ( MAX ( orcamento_pessoal[data_mes] ), \"mmm/yy\" )", None),
    ("6 Dica", "Liquidado no mês dica",
     "VAR m = [Liquidado no mês]\nRETURN IF ( ISBLANK ( m ), \"—\", \"R$ \" & FORMAT ( m / 1000000, \"#,0.0\" ) & \" mi\" )", None),
    ("6 Dica", "Média dica", "\"média: R$ \" & FORMAT ( CALCULATE ( [Custo por servidor ativo], ALL ( universidades ) ), \"#,0\" )", None),
    ("6 Dica", "Empenhado elemento comparação", "FORMAT ( DIVIDE ( [Liquidado acumulado], [Empenhado] ), \"0.0%\" ) & \" já liquidado\"", None),
    ("6 Dica", "Pago comparação", "FORMAT ( DIVIDE ( [Pago], [Liquidado acumulado] ), \"0.0%\" ) & \" do liquidado\"", None),
    ("6 Dica", "Liquidado no mês comparação",
     "VAR m = [Liquidado no mês]\nVAR mm = CALCULATE ( [Liquidado no mês], DATEADD ( dim_calendario[data], -1, MONTH ) )\n"
     "RETURN IF ( ISBLANK ( m ), \"mês sem retrato\", IF ( ISBLANK ( mm ) || mm = 0, \"sem mês anterior\", FORMAT ( DIVIDE ( m, mm ) - 1, \"▲ 0.0%;▼ 0.0%\" ) & \" sobre o mês anterior\" ) )", None),
    ("6 Dica", "Dica mês",
     "VAR s = SELECTEDVALUE ( dim_universidade[sigla], \"Universidades escolhidas\" )\nVAR m = SELECTEDVALUE ( dim_calendario[Mês] )\n"
     "RETURN s & \" · \" & IF ( ISBLANK ( m ), \"\" & MAX ( dim_calendario[ano] ), m & \"/\" & MAX ( dim_calendario[ano] ) )", None),
    ("6 Dica", "Dica elemento",
     "COALESCE ( SELECTEDVALUE ( dim_elemento[Elemento] ), \"Todos os elementos\" ) & \" · \" & MAX ( dim_calendario[ano] )", None),
    ("6 Dica", "Dica universidade", "COALESCE ( SELECTEDVALUE ( universidades[universidade] ), \"66 universidades\" ) & \" · 2025\"", None),
    ("6 Dica", "Custo contra a média %",
     "DIVIDE ( [Custo por servidor ativo], CALCULATE ( [Custo por servidor ativo], ALL ( universidades ) ) ) - 1", VAR),
    ("6 Dica", "Custo contra a média comparação", "\"contra a média das 66\"", None),
    ("6 Dica", "Servidores dica comparação", "\"ativos em dez/25\"", None),
    ("6 Dica", "Liquidado ativo comparação", "\"pessoal ativo em 2025\"", None),
    ("6 Dica", "Liquidado pessoal ativo", "SUM ( universidades[liquidado_pessoal_ativos] )", REAL),
    ("6 Dica", "Aposentadorias % do quadro", "DIVIDE ( [Aposentadorias previstas], [Servidores] )", PCT),
    ("4 Comparação", "Posição no custo",
     "IF ( HASONEVALUE ( universidades[universidade] ), RANKX ( ALL ( universidades[universidade] ), [Custo por servidor ativo] ) )", INT),
]


# ---------------------------------------------------------------- modelo
def coluna(tab, nome, tipo, chave=False, ordenar=None, oculta=False, formato=None, resumo="none"):
    c = {"name": nome, "dataType": tipo, "lineageTag": guid("col", tab, nome), "sourceColumn": nome, "summarizeBy": resumo}
    if chave:
        c["isKey"] = True
    if ordenar:
        c["sortByColumn"] = ordenar
    if oculta:
        c["isHidden"] = True
    if formato:
        c["formatString"] = formato
    return c


def tabela(nome, cols, m, extra=None):
    t = {"name": nome, "lineageTag": guid("tab", nome), "columns": [coluna(nome, *c[:2], **(c[2] if len(c) > 2 else {})) for c in cols],
         "partitions": [{"name": nome, "mode": "import", "source": {"type": "m", "expression": m}}],
         "annotations": [{"name": "PBI_ResultType", "value": "Table"}]}
    t.update(extra or {})
    return t


def modelo():
    dmy = {"formato": "dd/mm/yyyy"}
    tabelas = [
        tabela("orcamento_pessoal", [("mes", "string"), ("universidade", "string", {"oculta": True}), ("elemento", "string", {"oculta": True}),
                                     ("dotacao_inicial", "decimal", {"formato": REAL, "resumo": "sum"}),
                                     ("dotacao_atualizada", "decimal", {"formato": REAL, "resumo": "sum"}),
                                     ("empenhado", "decimal", {"formato": REAL, "resumo": "sum"}), ("liquidado", "decimal", {"formato": REAL, "resumo": "sum"}),
                                     ("pago", "decimal", {"formato": REAL, "resumo": "sum"}), ("data_mes", "dateTime", {"oculta": True, **dmy})], M_ORC),
        tabela("quadro", [("mes", "string"), ("universidade", "string", {"oculta": True}), ("servidores", "int64", {"resumo": "sum"}),
                          ("fonte", "string"), ("data_mes", "dateTime", {"oculta": True, **dmy})], M_QUADRO),
        tabela("aposentadorias", [("retrato", "string"), ("universidade", "string", {"oculta": True}), ("ano_previsto", "int64"),
                                  ("cargo", "string"), ("escolaridade_cargo", "string"), ("aposentadorias", "int64", {"resumo": "sum"})], M_APOS),
        tabela("universidades", [("mes", "string"), ("universidade", "string"), ("servidores", "int64", {"resumo": "sum"}),
                                 ("liquidado_pessoal", "decimal", {"formato": REAL, "resumo": "sum"}),
                                 ("liquidado_pessoal_ativos", "decimal", {"formato": REAL, "resumo": "sum"})], M_UNIV),
        tabela("dim_elemento", [("codigo_elemento", "string", {"chave": True}), ("Elemento", "string", {"ordenar": "Ordem"}), ("Grupo", "string"),
                                ("Ordem", "int64", {"oculta": True})], M_ELEM),
        tabela("dim_universidade", [("sigla", "string", {"chave": True}), ("Universidade", "string")], M_UNI),
        tabela("dim_calendario", [("data", "dateTime", {"chave": True, **dmy}), ("ano", "int64"), ("mes", "int64"),
                                  ("Mês", "string", {"ordenar": "MesNum"}), ("MesNum", "int64", {"oculta": True})], M_CAL, {"dataCategory": "Time"}),
        {"name": "Medidas", "lineageTag": guid("tab", "Medidas"),
         "columns": [{"name": "Placeholder", "dataType": "string", "isHidden": True, "isNameInferred": False,
                      "lineageTag": guid("col", "Medidas", "Placeholder"), "sourceColumn": "[Placeholder]", "type": "calculatedTableColumn"}],
         "partitions": [{"name": "Medidas", "mode": "import", "source": {"type": "calculated", "expression": 'DATATABLE("Placeholder",STRING,{{""}})'}}],
         "measures": [{"name": n, "expression": e, **({"formatString": f} if f else {}), "displayFolder": pasta, "lineageTag": guid("med", n)}
                      for pasta, n, e, f in MEDIDAS]},
    ]
    rel = [("orcamento_pessoal", "data_mes", "dim_calendario", "data"), ("orcamento_pessoal", "universidade", "dim_universidade", "sigla"),
           ("orcamento_pessoal", "elemento", "dim_elemento", "codigo_elemento"), ("quadro", "data_mes", "dim_calendario", "data"),
           ("quadro", "universidade", "dim_universidade", "sigla"), ("aposentadorias", "universidade", "dim_universidade", "sigla")]
    # a fonte das tabelas na ordem das consultas
    ordem = ["CaminhoDados"] + CSVS + ["dim_elemento", "dim_universidade", "dim_calendario"]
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
                            {"name": "PBI_QueryOrder", "value": json.dumps(ordem)},
                            {"name": "PBI_ProTooling", "value": '["DevMode"]'}],
        },
    }


# ---------------------------------------------------------------- relatório
def paginas():
    uni = lambda p: filtro(p + "_uni", 16, 224, "dim_universidade", "Universidade", "Universidade", False, "'UFMT · Universidade Federal de Mato Grosso'")
    ano = lambda p: filtro(p + "_ano", 248, 120, "dim_calendario", "ano", "Ano", True, "2026L")
    mes_ordem = (campo("dim_calendario", "Mês"), "Ascending")
    def barras(milhoes=False):
        o = {**eixos(legenda=False), "dataPoint": [{"properties": {"fill": cor(AC)}}],
             "labels": [{"properties": {"show": lit("true"), "fontSize": lit("11D"), "color": cor(NAVY), "labelPosition": lit("'OutsideEnd'")}}]}
        if milhoes:  # em milhões com uma casa: "R$ 1,4 Mi" em vez de "R$ 0,00 Bi"
            o["labels"][0]["properties"].update({"labelDisplayUnits": lit("1000000D"), "labelPrecision": lit("1L")})
            o["valueAxis"][0]["properties"]["labelDisplayUnits"] = lit("1000000D")
        return o
    nav = 416
    orc = [
        *faixa("orc", "Orçamento de pessoal: previsto, comprometido, realizado e projetado",
               "Universidades federais do Centro-Oeste · valores acumulados no ano · dado público do Raio-X (SEGES/MGI)", nav),
        uni("orc"), ano("orc"),
        *kpi("orc_dot", 392, 168, "Dotação atualizada", "Dotação (previsto)", "Dotação comparação"),
        *kpi("orc_emp", 568, 168, "% empenhado", "Empenhado", "Empenhado comparação"),
        *kpi("orc_liq", 744, 168, "% liquidado", "Liquidado", "Liquidado comparação"),
        *kpi("orc_proj", 920, 168, "Projeção do ano", "Projeção do ano", "Projeção comparação"),
        *kpi("orc_sobra", 1096, 168, "Sobra projetada", "Sobra projetada", "Sobra comparação", "Sobra cor"),
        com_dica(visual("orc_linhas", "lineChart", 16, CORPO_Y, 624, 240,
               {"Category": [proj("dim_calendario", "Mês", nome="Mês")],
                "Y": [M("Dotação atualizada", "Dotação (previsto)"), M("Empenhado", "Empenhado"), M("Liquidado acumulado", "Liquidado")]},
               {**eixos(), **series(("Dotação atualizada", NAVY, True), ("Empenhado", AA, False), ("Liquidado acumulado", AC, False))},
               ("M", "Título acumulado"), ordem=mes_ordem), "dica_mes"),
        com_dica(visual("orc_mes", "clusteredColumnChart", 16, 432, 624, 240,
               {"Category": [proj("dim_calendario", "Mês", nome="Mês")], "Y": [M("Liquidado no mês", "Liquidado no mês")]},
               barras(), "Liquidado em cada mês (R$)", ordem=mes_ordem), "dica_mes"),
        com_dica(visual("orc_elem", "clusteredBarChart", 656, CORPO_Y, 608, 488,
               {"Category": [proj("dim_elemento", "Elemento", nome="Elemento da despesa")], "Y": [M("Liquidado acumulado", "Liquidado")]},
               barras(True), "Para onde vai o dinheiro: liquidado por elemento da despesa (R$)",
               ordem=(campo("Medidas", "Liquidado acumulado", True), "Descending")), "dica_elem"),
        rodape("orc", "Fonte: Raio-X da Administração Pública Federal (SEGES/MGI), retratos mensais jan/2020 a mai/2026 · só despesa primária de Pessoal e encargos sociais · jun/2024 a jun/2025 não publicados."),
    ]
    destaque = lambda m: {"properties": {"backColor": cor_m("Cor linha universidade")},
                          "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "Medidas." + m}}
    quadro = [
        *faixa("quadro", "Quadro de pessoal e custo por servidor",
               "Servidores do quadro (ativo permanente), aposentadorias previstas e o custo por servidor nas 66 universidades federais", nav),
        uni("quadro"), ano("quadro"),
        *kpi("quadro_serv", 376, 216, "Servidores", "Servidores no quadro", "Servidores comparação"),
        *kpi("quadro_apos", 600, 216, "Aposentadorias previstas", "Aposentadorias até 2030", "Aposentadorias comparação"),
        *kpi("quadro_custo_u", 824, 216, "Custo por servidor da universidade", "Custo por servidor ativo", "Custo comparação"),
        *kpi("quadro_pos", 1048, 216, "Posição da universidade", "Posição no custo", "Posição comparação"),
        com_campos(visual("quadro_linha", "lineChart", 16, CORPO_Y, 624, 240,
               {"Category": [proj("dim_calendario", "Mês", nome="Mês")], "Y": [M("Servidores", "Servidores")]},
               {**eixos(legenda=False), **series(("Servidores", AC, False))}, "Servidores no quadro, mês a mês", ordem=mes_ordem),
                   ("Variação do quadro", "Variação sobre dezembro do ano anterior")),
        com_campos(visual("quadro_apos_ano", "clusteredColumnChart", 16, 432, 624, 240,
               {"Category": [proj("aposentadorias", "ano_previsto", nome="Ano previsto")], "Y": [M("Aposentadorias previstas", "Aposentadorias previstas")]},
               barras(), "Aposentadorias previstas por ano"), ("Aposentadorias % do quadro", "% do quadro atual")),
        com_dica(visual("quadro_custo", "pivotTable", 656, CORPO_Y, 608, 488,
               {"Rows": [proj("universidades", "universidade", nome="Universidade")],
                "Values": [M("Servidores ativos (comparação)", "Servidores"),
                           M("Custo por servidor ativo", "Custo por servidor (R$/ano)"), M("Posição no custo", "Posição")]},
               {**tabela_fmt("12D"), "subTotals": [{"properties": {"rowSubtotals": lit("false")}}],
                "values": tabela_fmt("12D")["values"] + [destaque(m) for m in ("Servidores ativos (comparação)", "Custo por servidor ativo", "Posição no custo")]},
               ("M", "Título comparação"), ordem=(campo("Medidas", "Custo por servidor ativo", True), "Descending")), "dica_uni"),
        rodape("quadro", "Fonte: Raio-X (SEGES/MGI) · quadro: ativo permanente · aposentadorias do retrato de mai/2026 · custo: liquidado de 2025 com pessoal ativo / servidores em dez/2025."),
    ]
    return [("orcamento", "Orçamento", orc), ("quadro", "Quadro e comparação", quadro)]


def paginas_dica():
    """dicas ao passar o mouse: o mês (linha e colunas), o elemento da despesa e a universidade da comparação"""
    mes = dica("dica_mes", "Dica mês", [
        ("Dotação atualizada", "Dotação", "Dotação comparação", None),
        ("% empenhado", "Empenhado", "Empenhado dica", None),
        ("% liquidado", "Liquidado", "Liquidado dica", None),
        ("Liquidado no mês dica", "Liquidado no mês", "Liquidado no mês comparação", None)])
    elem = dica("dica_elem", "Dica elemento", [
        ("Liquidado acumulado", "Liquidado", "Liquidado dica", None),
        ("Participação no liquidado %", "Peso no total", "Participação comparação", None),
        ("Empenhado", "Empenhado", "Empenhado elemento comparação", None),
        ("Pago", "Pago", "Pago comparação", None)])
    uni = dica("dica_uni", "Dica universidade", [
        ("Custo por servidor ativo", "Custo por servidor", "Média dica", None),
        ("Custo contra a média %", "Contra a média", "Custo contra a média comparação", None),
        ("Servidores ativos (comparação)", "Servidores", "Servidores dica comparação", None),
        ("Liquidado pessoal ativo", "Liquidado ativo", "Liquidado ativo comparação", None)])
    return [("dica_mes", "Dica: mês", mes), ("dica_elem", "Dica: elemento", elem), ("dica_uni", "Dica: universidade", uni)]


def plataforma(tipo):
    return {"$schema": SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": tipo, "displayName": TITULO}, "config": {"version": "2.0", "logicalId": guid("item", tipo)}}


def relatorio(destino):
    gravar(destino / ".platform", plataforma("Report"))
    gravar(destino / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                         "datasetReference": {"byPath": {"path": "../%s.SemanticModel" % NOME}}})
    d = destino / "definition"
    gravar(d / "version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    tema = {"name": "Orcamento", "dataColors": [AC, AA, NAVY, BOM, RUIM, "#7A5AF8", "#0B8FA8", "#C77700"],
            "foreground": NAVY, "background": "#FFFFFF", "tableAccent": AC, "good": BOM, "bad": RUIM, "textClasses": {
                "label": {"fontFace": FONTE, "fontSize": 11, "color": NAVY}, "title": {"fontFace": FONTE, "fontSize": 13, "color": NAVY},
                "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 20, "color": NAVY}},
            "visualStyles": {"*": {"*": {"dropShadow": [{"show": False}], "visualHeader": [{"show": False}], **DICA_TEMA}}}}
    gravar(destino / "StaticResources" / "RegisteredResources" / "Orcamento.json", tema)
    base = destino / "StaticResources" / "SharedResources" / "BaseThemes" / (TEMA_BASE + ".json")
    base.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(AQUI.parent / "06-powerbi" / "recursos" / (TEMA_BASE + ".json"), base)
    versao = {"visual": "2.13.0", "report": "3.4.0", "page": "2.3.1"}
    gravar(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {"baseTheme": {"name": TEMA_BASE, "reportVersionAtImport": versao, "type": "SharedResources"},
                            "customTheme": {"name": "Orcamento.json", "reportVersionAtImport": versao, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": TEMA_BASE, "path": "BaseThemes/%s.json" % TEMA_BASE, "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "Orcamento.json", "path": "Orcamento.json", "type": "CustomTheme"}]}],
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
    return pags


def esperados(r):
    br = lambda v: "R$ " + "{:,.0f}".format(v).replace(",", ".")
    pc = lambda x, s="": ("{:%s.1f}%%" % s).format(100 * x).replace(".", ",")
    t = ["| Universidade | Dotação (mai/26) | % empenhado | % liquidado | Fatia média de maio | Projeção 2026 | Sobra | Crescimento | Servidores (mai/26) | Aposentadorias 2026–2030 | Posição no custo |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    pos = {x["u"]: i + 1 for i, x in enumerate(r["comparacao"]["lista"])}
    for s in analise.SIGLAS:
        u = r["u"][s]
        d, p = u["serie"][r["ultimo"]], u["projecao"]
        t.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %d | %dº de %d |" % (
            s, br(d["dotacao_atualizada"]), pc(d["empenhado"] / d["dotacao_atualizada"]), pc(d["liquidado"] / d["dotacao_atualizada"]),
            ("%.2f%%" % (100 * p["fatia_media"])).replace(".", ","), br(p["projecao"]), br(p["sobra"]), pc(p["crescimento"], "+"),
            "{:,}".format(u["quadro"][max(u["quadro"])]).replace(",", "."), sum(u["aposentadorias"].values()), pos[s], len(pos)))
    return t


def main():
    r = analise.calcular()
    for p in [AQUI / (NOME + ".SemanticModel"), AQUI / (NOME + ".Report")]:
        if p.exists():
            shutil.rmtree(p)
    gravar(AQUI / (NOME + ".pbip"), {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                     "artifacts": [{"report": {"path": NOME + ".Report"}}], "settings": {"enableAutoRecovery": True}})
    sm = AQUI / (NOME + ".SemanticModel")
    gravar(sm / ".platform", plataforma("SemanticModel"))
    gravar(sm / "definition.pbism", {"version": "4.2", "settings": {"qnaEnabled": False}})
    gravar(sm / "model.bim", modelo())
    pags = relatorio(AQUI / (NOME + ".Report"))
    (AQUI / "medidas.dax").write_text("".join("-- %s\n[%s] =\n%s\n\n" % (pasta, n, e) for pasta, n, e, _ in MEDIDAS), encoding="utf-8")
    (AQUI / "numeros_esperados.md").write_text(
        "# Números esperados no Power BI\n\nCom uma universidade escolhida e o ano em 2026, o relatório tem de mostrar estes valores "
        "(arredondados). São os mesmos da página do caso e da planilha `conferencia.xlsx`, que o Excel recalcula só com fórmulas.\n\n"
        + "\n".join(esperados(r)) + "\n", encoding="utf-8")
    n_vis = sum(len(v) for _, _, v in pags)
    print("PBIP gravado: %d tabelas, %d medidas, %d páginas, %d visuais" % (len(modelo()["model"]["tables"]), len(MEDIDAS), len(pags), n_vis))
    return {"tabelas": len(modelo()["model"]["tables"]), "medidas": len(MEDIDAS), "paginas": len(pags), "visuais": n_vis,
            "lista_medidas": [{"pasta": a, "nome": b, "expr": c} for a, b, c, _ in MEDIDAS],
            "paginas_info": [{"nome": nome, "visuais": [v["visual"]["visualType"] for v in vs]} for _, nome, vs in pags]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
    print((AQUI / "numeros_esperados.md").read_text(encoding="utf-8"))
