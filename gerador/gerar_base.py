#!/usr/bin/env python3
"""
Gerador da base fictícia do portfólio: uma rede de varejo de moda com dez
lojas, dois anos de vendas (jan/2025 a dez/2026), estoque, transferências,
metas, folha de vendedores e lançamentos contábeis para a DRE.

Nenhum dado vem de empresa real. Nomes, lojas, produtos e valores são
sorteados a partir de um seed; o mesmo seed reproduz a mesma base, centavo
por centavo.

Alguns acontecimentos são plantados de propósito (loja nova, reforma, saída
de gerente, desconto fora da política, lançamento duplicado, compra mal
dimensionada). Eles dão a história que os painéis do portfólio contam, e o
arquivo eventos_plantados.json funciona como gabarito: diz onde cada um está
e com quais números, para provar que o painel encontra o que deveria.

Dinheiro é guardado em centavos inteiros do começo ao fim. Por isso a DRE
fecha com a soma das vendas sem diferença de arredondamento.

Só usa a biblioteca padrão do Python 3.
"""

import csv
import json
import math
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

EMPRESA = "Arvoredo Moda"
INICIO = date(2025, 1, 1)
FIM = date(2026, 12, 31)
SEED_PADRAO = 2026

DELIMITADOR = ";"
ENCODING_CSV = "utf-8-sig"  # com BOM, para o Excel em português abrir certo

# ------------------------------------------------------------------ lojas
# id, cidade, uf, tipo, área m², cupons/dia de base, crescimento em 2026, abertura
LOJAS = [
    ("L01", "São Paulo", "SP", "shopping", 120, 34, 0.08, date(2014, 4, 10)),
    ("L02", "São Paulo", "SP", "rua", 95, 26, 0.03, date(2012, 9, 3)),
    ("L03", "Campinas", "SP", "shopping", 110, 31, 0.10, date(2016, 11, 18)),
    ("L04", "Campinas", "SP", "rua", 80, 20, -0.02, date(2013, 5, 6)),
    ("L05", "Ribeirão Preto", "SP", "shopping", 100, 28, 0.06, date(2018, 3, 22)),
    ("L06", "Sorocaba", "SP", "shopping", 95, 25, 0.04, date(2019, 8, 15)),
    ("L07", "Santos", "SP", "shopping", 100, 27, 0.05, date(2017, 10, 5)),
    ("L08", "São José dos Campos", "SP", "shopping", 90, 23, 0.07, date(2021, 4, 29)),
    ("L09", "Jundiaí", "SP", "rua", 70, 17, -0.04, date(2020, 2, 10)),
    ("L10", "Piracicaba", "SP", "shopping", 85, 22, 0.00, date(2025, 7, 12)),
]

# ------------------------------------------------------- eventos plantados
REFORMA = {"loja": "L04", "inicio": date(2026, 3, 2), "fim": date(2026, 3, 15),
           "custo": 86_400_00}
SAIDA_GERENTE = {"loja": "L06", "saida": date(2026, 5, 29), "entrada": date(2026, 7, 20),
                 "fatores": [(date(2026, 6, 1), date(2026, 7, 31), 0.78),
                             (date(2026, 8, 1), date(2026, 8, 31), 0.88)]}
DESCONTO_FORA = {"loja": "L03", "inicio": date(2026, 8, 1), "fim": date(2026, 10, 31),
                 "chance": 0.35, "opcoes_bp": (1500, 2000, 2500)}
ALUGUEL_DUPLICADO = {"loja": "L07", "competencia": "2026-05"}
COMPRA_CURTA = {"colecao": "OI26", "fator": 0.45}  # SKU mais popular, comprado de menos
COMPRA_LONGA = {"colecao": "PV25", "fator": 2.40}  # SKU menos popular, comprado demais

DESCONTO_MAXIMO_POLITICA_BP = 1000  # 10% fora de liquidação e Black Friday

# ------------------------------------------------------------- grade (tamanhos)
# A compra da rede usa a mesma grade padrão para toda categoria. A venda real de
# cada categoria tem a sua curva; o jeans (evento plantado E8) vende G e GG bem
# acima da grade padrão. O tamanho é sorteado num gerador próprio, depois da
# simulação: nenhum outro valor da base muda por causa dele.
TAMANHOS = ("P", "M", "G", "GG")
CURVA_PADRAO = (20, 35, 30, 15)
CURVAS = {
    "Blusa": (22, 38, 28, 12), "Camisa": (18, 36, 31, 15), "Vestido": (26, 38, 26, 10),
    "Saia": (24, 38, 27, 11), "Short": (20, 36, 30, 14), "Calça": (16, 32, 33, 19),
    "Jeans": (9, 26, 37, 28), "Casaco": (17, 35, 32, 16), "Tricô": (19, 36, 31, 14),
    "Básico": (18, 34, 32, 16),
}
CATEGORIA_GRADE = "Jeans"

# ------------------------------------------------------- demanda e calendário
# fator do mês (índice 1 a 12) e do dia da semana (segunda = 0)
FATOR_MES = [None, 0.88, 0.72, 0.82, 0.88, 1.12, 1.02, 0.92, 0.86, 0.84, 0.92, 1.02, 1.12]
FATOR_SEMANA = [0.78, 0.84, 0.88, 0.94, 1.12, 1.42, 0.72]
FATOR_MEDIO = {"shopping": 0.91, "rua": 0.81}  # média anual dos fatores acima
ITENS_POR_CUPOM = (1, 2, 3, 4)
PESO_ITENS = (55, 28, 12, 5)
ITENS_DIA = 1.836  # itens médios por cupom (1,67) x peças médias por item (1,08)
CHANCE_DUAS_PECAS = 0.08
AFINIDADE_SIGMA = 0.55  # dispersão do gosto local por SKU entre lojas
RESERVA_CD = 0.15  # parte da compra de coleção que fica no CD para reposição
CHANCE_DEVOLUCAO = 0.03
MOTIVOS_DEVOLUCAO = ("Tamanho", "Desistência", "Defeito")
PESO_MOTIVOS = (60, 30, 10)

FORMAS = ("Crédito", "Débito", "Pix", "Dinheiro")
PESO_FORMAS = (55, 15, 22, 8)
TAXA_CARTAO_BP = {"Crédito": 310, "Débito": 140, "Pix": 0, "Dinheiro": 0}

FERIADOS_FIXOS = {
    (1, 1): "Confraternização Universal", (4, 21): "Tiradentes",
    (5, 1): "Dia do Trabalho", (9, 7): "Independência",
    (10, 12): "Nossa Senhora Aparecida", (11, 2): "Finados",
    (11, 15): "Proclamação da República", (11, 20): "Consciência Negra",
    (12, 25): "Natal",
}
FERIADOS_MOVEIS = {date(2025, 4, 18): "Sexta-feira Santa", date(2026, 4, 3): "Sexta-feira Santa"}
FACULTATIVOS = {
    date(2025, 3, 3): "Carnaval", date(2025, 3, 4): "Carnaval",
    date(2025, 6, 19): "Corpus Christi",
    date(2026, 2, 16): "Carnaval", date(2026, 2, 17): "Carnaval",
    date(2026, 6, 4): "Corpus Christi",
}
NOMES_MES = ["", "jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
NOMES_DIA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]

# ------------------------------------------------------------- produtos
COLECOES = [
    # código, nome, início, estação, fator de preço
    ("PV24", "Primavera-Verão 2024", date(2024, 7, 1), "PV", 0.96),
    ("OI25", "Outono-Inverno 2025", date(2025, 1, 1), "OI", 1.00),
    ("PV25", "Primavera-Verão 2025", date(2025, 7, 1), "PV", 1.00),
    ("OI26", "Outono-Inverno 2026", date(2026, 1, 1), "OI", 1.05),
    ("PV26", "Primavera-Verão 2026", date(2026, 7, 1), "PV", 1.05),
]
MESES_COLECAO = 7  # o último mês é a liquidação, junto com o lançamento da próxima

CATEGORIAS = {
    "Blusa": ((89, 159), ["Ombro a Ombro", "Cropped", "Manga Bufante", "Gola Alta", "Decote V", "Babado", "Laise", "Canelada"]),
    "Camisa": ((129, 199), ["Linho", "Oversized", "Listrada", "Cetim", "Alfaiataria"]),
    "Vestido": ((179, 329), ["Midi", "Longo", "Chemise", "Tubinho", "Envelope", "Tomara que Caia"]),
    "Saia": ((119, 199), ["Midi", "Plissada", "Envelope", "Lápis", "Godê"]),
    "Short": ((99, 159), ["Alfaiataria", "Linho", "Clochard", "Saia"]),
    "Calça": ((159, 259), ["Pantalona", "Alfaiataria", "Cargo", "Wide Leg", "Jogger"]),
    "Jeans": ((179, 289), ["Reta", "Mom", "Flare", "Skinny", "Wide Leg"]),
    "Casaco": ((249, 459), ["Trench", "Blazer", "Jaqueta", "Sobretudo", "Puffer"]),
    "Tricô": ((179, 299), ["Cardigã", "Suéter", "Colete", "Gola Rolê"]),
    "Acessório": ((49, 129), ["Bolsa", "Cinto", "Lenço", "Brinco", "Chapéu"]),
}
MIX = {
    "PV": {"Blusa": 6, "Vestido": 5, "Saia": 3, "Short": 3, "Calça": 2, "Jeans": 3, "Camisa": 2, "Acessório": 2},
    "OI": {"Blusa": 5, "Casaco": 4, "Tricô": 4, "Calça": 3, "Jeans": 4, "Vestido": 3, "Camisa": 1, "Acessório": 2},
}
CORES = {
    "PV": ["Off White", "Areia", "Verde Água", "Coral", "Azul Céu", "Amarelo", "Floral", "Listrado"],
    "OI": ["Preto", "Caramelo", "Vinho", "Verde Musgo", "Marinho", "Chumbo", "Marrom", "Xadrez"],
}
BASICOS = [
    ("Camiseta Básica Branca", 59), ("Camiseta Básica Preta", 59),
    ("Camiseta Básica Marinho", 59), ("Camiseta Básica Mescla", 59),
    ("Regata Canelada Branca", 49), ("Regata Canelada Preta", 49),
    ("Regata Canelada Bege", 49), ("Legging Preta", 99), ("Legging Marinho", 99),
    ("Body Básico Preto", 79), ("Body Básico Branco", 79), ("Meia-calça Fio 40", 39),
]
PARTICIPACAO_BASICOS = 0.42  # peso dos básicos em relação a uma coleção cheia

# ---------------------------------------------------------------- equipe
NOMES = ["Ana", "Beatriz", "Camila", "Daniela", "Eduarda", "Fernanda", "Gabriela", "Helena",
         "Isabela", "Juliana", "Larissa", "Letícia", "Mariana", "Natália", "Patrícia", "Rafaela",
         "Sabrina", "Tatiane", "Vanessa", "Yasmin", "Bruna", "Carolina", "Débora", "Elaine",
         "Flávia", "Giovana", "Jéssica", "Karina", "Luana", "Mônica", "Priscila", "Renata",
         "Simone", "Thaís", "Vitória", "André", "Caio", "Diego", "Felipe", "Gustavo",
         "Henrique", "Igor", "Lucas", "Marcelo", "Rodrigo", "Thiago", "Vinícius"]
SOBRENOMES = ["Almeida", "Barros", "Cardoso", "Duarte", "Esteves", "Freitas", "Gomes", "Holanda",
              "Lacerda", "Macedo", "Nogueira", "Pacheco", "Queiroz", "Rezende", "Siqueira",
              "Teixeira", "Vasconcelos", "Xavier", "Amaral", "Brandão", "Campos", "Dantas",
              "Fonseca", "Guimarães", "Leal", "Moraes", "Peixoto", "Rocha", "Sampaio", "Torres"]
CARGOS = {
    # salário base (centavos), comissão (pontos-base), peso nas vendas, permanência (dias)
    "Gerente": (3800_00, 100, 0.45, (600, 2000)),
    "Vendedor Sênior": (2350_00, 350, 1.25, (300, 1500)),
    "Vendedor": (1950_00, 300, 1.00, (120, 900)),
}
REAJUSTE_SALARIO_2026 = 105  # % sobre o salário base
BENEFICIOS_MES = 480_00
ENCARGOS_BP = 3000

# --------------------------------------------------------------- despesas
ALUGUEL_M2 = {"shopping": 150_00, "rua": 95_00}
REAJUSTE_ALUGUEL_2026 = 1046  # por mil
CONDOMINIO_M2 = 40_00  # só shopping
FUNDO_PROMOCAO_BP = 1000  # sobre o aluguel, só shopping
ENERGIA_M2 = 9_00
RATEIO_SEDE = {2025: 9000_00, 2026: 9400_00}
IMPOSTO_BP = 800  # Simples Nacional, alíquota efetiva simplificada
MARKETING_BP = 80
MARKETING_FIXO = 1500_00

PLANO_CONTAS = [
    # código, conta, grupo, ordem do grupo, ordem da conta
    ("1.1", "Receita bruta de vendas", "Receita bruta", 1, 1),
    ("1.2", "Devoluções de vendas", "Deduções", 2, 2),
    ("1.3", "Impostos sobre vendas", "Deduções", 2, 3),
    ("2.1", "Custo das mercadorias vendidas", "CMV", 3, 4),
    ("3.1", "Salários", "Pessoal", 4, 5),
    ("3.2", "Comissões", "Pessoal", 4, 6),
    ("3.3", "Encargos sociais", "Pessoal", 4, 7),
    ("3.4", "Benefícios", "Pessoal", 4, 8),
    ("4.1", "Aluguel", "Ocupação", 5, 9),
    ("4.2", "Condomínio e fundo de promoção", "Ocupação", 5, 10),
    ("4.3", "Energia elétrica", "Ocupação", 5, 11),
    ("5.1", "Taxas de cartão", "Comerciais", 6, 12),
    ("5.2", "Marketing local", "Comerciais", 6, 13),
    ("6.1", "Rateio administrativo da sede", "Administrativas", 7, 14),
    ("6.2", "Manutenção e reformas", "Administrativas", 7, 15),
]

# --------------------------------------------------------------- tabelas
# tipos: t texto, i inteiro, d data, m moeda (centavos), p percentual (pontos-base)
TABELAS = {
    "dim_loja": [("id_loja", "t"), ("nome", "t"), ("cidade", "t"), ("uf", "t"), ("tipo", "t"),
                 ("area_m2", "i"), ("data_abertura", "d")],
    "dim_vendedor": [("id_vendedor", "t"), ("nome", "t"), ("id_loja", "t"), ("cargo", "t"),
                     ("data_admissao", "d"), ("data_desligamento", "d"), ("salario_base", "m"),
                     ("pct_comissao", "p")],
    "dim_produto": [("sku", "t"), ("descricao", "t"), ("categoria", "t"), ("colecao", "t"),
                    ("inicio_venda", "d"), ("fim_venda", "d"), ("preco_tabela", "m"),
                    ("custo_unitario", "m")],
    "dim_calendario": [("data", "d"), ("ano", "i"), ("mes", "i"), ("nome_mes", "t"),
                       ("competencia", "t"), ("trimestre", "i"), ("dia", "i"), ("dia_semana", "t"),
                       ("semana_inicio", "d"), ("semana_fim", "d"), ("feriado", "t"), ("evento", "t")],
    "dim_conta": [("codigo_conta", "t"), ("conta", "t"), ("grupo", "t"), ("ordem_grupo", "i"),
                  ("ordem_conta", "i")],
    "fato_venda": [("id_cupom", "i"), ("item", "i"), ("data", "d"), ("id_loja", "t"),
                   ("id_vendedor", "t"), ("sku", "t"), ("quantidade", "i"), ("preco_tabela", "m"),
                   ("desconto_pct", "p"), ("valor_bruto", "m"), ("valor_desconto", "m"),
                   ("valor_liquido", "m"), ("custo_total", "m"), ("forma_pagamento", "t"),
                   ("tamanho", "t")],
    "fato_devolucao": [("id_devolucao", "i"), ("data", "d"), ("id_loja", "t"), ("id_cupom", "i"),
                       ("item", "i"), ("id_vendedor", "t"), ("sku", "t"), ("quantidade", "i"),
                       ("valor", "m"), ("custo", "m"), ("motivo", "t")],
    "fato_meta": [("competencia", "t"), ("id_loja", "t"), ("id_vendedor", "t"), ("meta_valor", "m")],
    "fato_folha": [("competencia", "t"), ("id_vendedor", "t"), ("id_loja", "t"),
                   ("dias_ativos", "i"), ("salario", "m"), ("comissao", "m")],
    "fato_entrada_estoque": [("id_entrada", "i"), ("data", "d"), ("id_loja", "t"), ("sku", "t"),
                             ("quantidade", "i"), ("tipo", "t")],
    "fato_transferencia": [("id_transferencia", "i"), ("sku", "t"), ("quantidade", "i"),
                           ("id_loja_origem", "t"), ("id_loja_destino", "t"),
                           ("data_envio", "d"), ("data_recebimento", "d")],
    "fato_saida_outlet": [("id_saida", "i"), ("data", "d"), ("id_loja", "t"), ("sku", "t"),
                          ("quantidade", "i"), ("valor_custo", "m")],
    "fato_estoque_mensal": [("competencia", "t"), ("id_loja", "t"), ("sku", "t"),
                            ("quantidade", "i"), ("valor_custo", "m")],
    "fato_lancamento": [("id_lancamento", "i"), ("data", "d"), ("competencia", "t"),
                        ("id_loja", "t"), ("codigo_conta", "t"), ("historico", "t"),
                        ("documento", "t"), ("valor", "m")],
}


def coluna(tabela, nome):
    """Posição de uma coluna na tupla da tabela."""
    return [c for c, _ in TABELAS[tabela]].index(nome)


# ================================================================ apoio

def _pct(valor, bp):
    """valor x bp / 10000, arredondado meio-para-cima, com sinal preservado."""
    sinal = -1 if valor < 0 else 1
    return sinal * ((abs(valor) * bp + 5000) // 10000)


def _proporcional(valor, num, den):
    """valor x num / den, arredondado meio-para-cima (valor e num >= 0)."""
    return (2 * valor * num + den) // (2 * den)


def _competencia(d):
    return "%04d-%02d" % (d.year, d.month)


def _fim_do_mes(d):
    proximo = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return proximo - timedelta(days=1)


def _somar_meses(d, n):
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def _dias(inicio, fim):
    d = inicio
    while d <= fim:
        yield d
        d += timedelta(days=1)


def _meses(inicio, fim):
    d = date(inicio.year, inicio.month, 1)
    while d <= fim:
        yield d
        d = _somar_meses(d, 1)


def _enesimo_dia_semana(ano, mes, dia_semana, n):
    d = date(ano, mes, 1)
    d += timedelta(days=(dia_semana - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _black_friday(ano):
    return _enesimo_dia_semana(ano, 11, 3, 4) + timedelta(days=1)


def _poisson(rng, lam):
    if lam <= 0:
        return 0
    if lam > 40:
        return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))
    limite, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limite:
            return k
        k += 1


# =========================================================== calendário

def _evento(d):
    bf = _black_friday(d.year)
    delta_bf = (d - bf).days
    if delta_bf == 0:
        return "Black Friday", 2.4
    if 1 <= delta_bf <= 2:
        return "Fim de semana Black Friday", 1.5
    if -7 <= delta_bf <= -1:
        return "Semana Black Friday", 1.1
    maes = _enesimo_dia_semana(d.year, 5, 6, 2)
    if -7 <= (d - maes).days <= -1:
        return "Semana do Dia das Mães", 1.35
    if d.month == 6 and 7 <= d.day <= 12:
        return "Dia dos Namorados", 1.2
    pais = _enesimo_dia_semana(d.year, 8, 6, 2)
    if -6 <= (d - pais).days <= -1:
        return "Dia dos Pais", 1.1
    if d.month == 12 and 15 <= d.day <= 23:
        return "Natal", 1.6
    if d.month == 12 and d.day == 24:
        return "Véspera de Natal", 1.3
    if d.month == 12 and d.day >= 26:
        return "Pós-Natal", 0.85
    return "", 1.0


def _montar_calendario(inicio, fim):
    cal = {}
    for d in _dias(inicio, fim):
        feriado = FERIADOS_FIXOS.get((d.month, d.day)) or FERIADOS_MOVEIS.get(d, "")
        evento, fator = _evento(d)
        cal[d] = {"feriado": feriado, "facultativo": FACULTATIVOS.get(d, ""),
                  "evento": evento, "fator": fator}
    return cal


def _linhas_calendario(cal):
    linhas = []
    for d in sorted(cal):
        info = cal[d]
        inicio_semana = d - timedelta(days=(d.weekday() + 1) % 7)  # domingo
        rotulo = info["feriado"] or info["facultativo"]
        linhas.append((d, d.year, d.month, NOMES_MES[d.month], _competencia(d),
                       (d.month - 1) // 3 + 1, d.day, NOMES_DIA[d.weekday()],
                       inicio_semana, inicio_semana + timedelta(days=6), rotulo, info["evento"]))
    return linhas


# ================================================================ lojas

def _montar_lojas():
    lojas = []
    for id_loja, cidade, uf, tipo, area, base, cresc, abertura in LOJAS:
        lojas.append({"id": id_loja, "nome": "%s %s" % (cidade, "Shopping" if tipo == "shopping" else "Centro"),
                      "cidade": cidade, "uf": uf, "tipo": tipo, "area": area, "base": base,
                      "cresc": cresc, "abertura": abertura})
    return lojas


def _loja_aberta(loja, d, cal):
    if d < loja["abertura"]:
        return False
    if loja["id"] == REFORMA["loja"] and REFORMA["inicio"] <= d <= REFORMA["fim"]:
        return False
    if (d.month, d.day) in ((1, 1), (12, 25)):
        return False
    if loja["tipo"] == "rua" and (d.weekday() == 6 or cal[d]["feriado"]):
        return False
    return True


def _crescimento(loja, d):
    return 1 + loja["cresc"] if d.year >= 2026 else 1.0


def _fator_dia(loja, d, cal):
    info = cal[d]
    f = FATOR_MES[d.month] * FATOR_SEMANA[d.weekday()] * info["fator"] * _crescimento(loja, d)
    if info["feriado"]:
        f *= 1.1  # só shopping chega aqui: rua fecha em feriado
    if info["facultativo"]:
        f *= 0.6 if loja["tipo"] == "rua" else 0.9
    dias_aberta = (d - loja["abertura"]).days
    if dias_aberta == 0:
        f *= 1.6
    elif dias_aberta < 90:
        f *= 0.65 + 0.35 * dias_aberta / 90
    if loja["id"] == SAIDA_GERENTE["loja"]:
        for ini, fim, fator in SAIDA_GERENTE["fatores"]:
            if ini <= d <= fim:
                f *= fator
    return f


# ============================================================= produtos

def _montar_produtos(rng):
    produtos, colecoes = [], []
    for codigo, nome, inicio, estacao, fator_preco in COLECOES:
        fim = _fim_do_mes(_somar_meses(inicio, MESES_COLECAO - 1))
        colecoes.append({"codigo": codigo, "nome": nome, "inicio": inicio, "fim": fim})
        usados, n = set(), 0
        for categoria, qtd in MIX[estacao].items():
            (lo, hi), modelos = CATEGORIAS[categoria]
            for _ in range(qtd):
                while True:
                    modelo, cor = rng.choice(modelos), rng.choice(CORES[estacao])
                    desc = ("%s %s" % (modelo, cor)) if categoria == "Acessório" else \
                        "%s %s %s" % (categoria, modelo, cor)
                    if desc not in usados:
                        usados.add(desc)
                        break
                n += 1
                # preço ancorado no meio da faixa da categoria: a diferença entre
                # coleções fica no fator de preço, não no acaso do sorteio
                reais = (lo + hi) / 2 * fator_preco * rng.uniform(0.85, 1.15)
                preco = int(reais // 10) * 10_00 + 9_90
                custo = int(round(preco * rng.uniform(0.38, 0.46)))
                produtos.append({"sku": "%s-%03d" % (codigo, n), "descricao": desc,
                                 "categoria": categoria, "colecao": codigo, "inicio": inicio,
                                 "fim": fim, "preco": preco, "custo": custo,
                                 "peso": rng.lognormvariate(0, 0.6),
                                 "compra_fator": rng.uniform(0.85, 1.30)})
    # compras mal dimensionadas (eventos plantados)
    curta = max((p for p in produtos if p["colecao"] == COMPRA_CURTA["colecao"]), key=lambda p: p["peso"])
    curta["compra_fator"] = COMPRA_CURTA["fator"]
    longa = min((p for p in produtos if p["colecao"] == COMPRA_LONGA["colecao"]), key=lambda p: p["peso"])
    longa["compra_fator"] = COMPRA_LONGA["fator"]

    peso_colecao = sum(p["peso"] for p in produtos) / len(COLECOES)
    basicos = []
    for i, (desc, reais) in enumerate(BASICOS, 1):
        preco = reais * 100 + 90
        basicos.append({"sku": "BAS-%03d" % i, "descricao": desc, "categoria": "Básico",
                        "colecao": "BAS", "inicio": None, "fim": None, "preco": preco,
                        "custo": int(round(preco * rng.uniform(0.36, 0.42))),
                        "peso": rng.lognormvariate(0, 0.3), "compra_fator": 1.0})
    escala = PARTICIPACAO_BASICOS * peso_colecao / sum(b["peso"] for b in basicos)
    for b in basicos:
        b["peso"] *= escala
    produtos.extend(basicos)
    return produtos, colecoes, {"curta": curta["sku"], "longa": longa["sku"]}


# ================================================================ equipe

def _montar_equipe(rng, lojas, inicio, fim):
    vendedores, usados, seq = [], set(), 0
    alvo_desconto = None

    def novo_nome():
        while True:
            nome = "%s %s" % (rng.choice(NOMES), rng.choice(SOBRENOMES))
            if nome not in usados:
                usados.add(nome)
                return nome

    for loja in lojas:
        cargos = ["Gerente", "Vendedor Sênior"] + ["Vendedor"] * (3 if loja["base"] >= 25 else 2)
        for i_slot, cargo in enumerate(cargos):
            salario, comissao, peso, (perm_min, perm_max) = CARGOS[cargo]
            saida_gerente = loja["id"] == SAIDA_GERENTE["loja"] and cargo == "Gerente"
            forcar_ativo = loja["id"] == DESCONTO_FORA["loja"] and i_slot == 2
            ancora = DESCONTO_FORA["inicio"] - timedelta(days=60)
            if loja["abertura"] > inicio:
                adm = loja["abertura"] - timedelta(days=10)
            else:
                adm = inicio - timedelta(days=rng.randint(60, 1800))
            while adm <= fim:
                desl = adm + timedelta(days=rng.randint(perm_min, perm_max))
                proxima = desl + timedelta(days=rng.randint(7, 25))
                if saida_gerente and adm <= SAIDA_GERENTE["saida"] <= desl:
                    desl, proxima = SAIDA_GERENTE["saida"], SAIDA_GERENTE["entrada"]
                elif saida_gerente and adm >= SAIDA_GERENTE["entrada"]:
                    desl = None
                elif saida_gerente and proxima > SAIDA_GERENTE["saida"]:
                    proxima = desl + timedelta(days=1)  # a vaga não fica aberta até a saída plantada
                if forcar_ativo and desl is not None and desl >= ancora:
                    desl = None
                if desl is not None and desl > fim:
                    desl = None
                seq += 1
                v = {"id": "V%03d" % seq, "nome": novo_nome(), "id_loja": loja["id"],
                     "cargo": cargo, "adm": adm, "desl": desl, "salario": salario,
                     "comissao": comissao, "peso": peso * rng.uniform(0.8, 1.2)}
                vendedores.append(v)
                if forcar_ativo and desl is None:
                    alvo_desconto = v["id"]
                if desl is None:
                    break
                adm = proxima
                if forcar_ativo and adm > ancora:
                    adm = max(ancora, desl + timedelta(days=1))
    return vendedores, alvo_desconto


def _ativo(v, d):
    return v["adm"] <= d and (v["desl"] is None or d <= v["desl"])


# ============================================================== simulação

def _simular(rng, lojas, cal, produtos, colecoes, vendedores, alvo_desconto, inicio, fim):
    prod = {p["sku"]: p for p in produtos}
    col = {c["codigo"]: c for c in colecoes}
    por_loja = {l["id"]: l for l in lojas}
    equipe = defaultdict(list)
    for v in vendedores:
        equipe[v["id_loja"]].append(v)

    estoque = defaultdict(int)
    reserva = defaultdict(int)
    perdidas = defaultdict(int)
    alocacoes = defaultdict(list)
    chegadas = defaultdict(list)
    retornos = defaultdict(list)
    vendas, devolucoes, entradas, transferencias, estoque_mensal, outlet = [], [], [], [], [], []
    seq = {"cupom": 0, "entrada": 0, "transf": 0, "dev": 0, "outlet": 0}

    peso_basicos = sum(p["peso"] for p in produtos if p["colecao"] == "BAS")
    peso_ref = {c["codigo"]: sum(p["peso"] for p in produtos if p["colecao"] == c["codigo"]) + peso_basicos
                for c in colecoes}
    peso_ref["BAS"] = sum(peso_ref[c] for c in col) / len(col)

    # gosto local: cada loja vende cada SKU num ritmo próprio, que o planejamento
    # de compra não conhece. É isso que faz sobrar numa loja e faltar em outra.
    afinidade = {(l["id"], p["sku"]): rng.lognormvariate(0, AFINIDADE_SIGMA if p["colecao"] != "BAS" else 0.15)
                 for l in lojas for p in produtos}

    def em_liquidacao(p, d):
        c = col.get(p["colecao"])
        return c is not None and (d.year, d.month) == (c["fim"].year, c["fim"].month)

    def esperado(loja, p, d, peso_total):
        return (loja["base"] * _crescimento(loja, d) * ITENS_DIA * FATOR_MEDIO[loja["tipo"]]
                * p["peso"] / peso_total)

    def entrada(d, id_loja, sku, qtd, tipo):
        seq["entrada"] += 1
        estoque[(id_loja, sku)] += qtd
        entradas.append((seq["entrada"], d, id_loja, sku, qtd, tipo))

    # --- compras de coleção: a maior parte vai para as lojas no lançamento, o resto fica no CD
    for c in colecoes:
        if c["fim"] < inicio or c["inicio"] > fim:
            continue
        herdada = c["inicio"] < inicio
        data0 = inicio if herdada else c["inicio"]
        if (data0.month, data0.day) == (1, 1) and not herdada:
            data0 += timedelta(days=1)
        dias = (c["fim"] - data0).days + 1
        for p in (p for p in produtos if p["colecao"] == c["codigo"]):
            total = 0.0
            for loja in lojas:
                if loja["abertura"] > fim or loja["abertura"] > c["fim"] - timedelta(days=31):
                    continue
                if loja["abertura"] <= data0:
                    dias_loja, d_ent = dias, data0
                else:
                    dias_loja, d_ent = (c["fim"] - loja["abertura"]).days + 1, loja["abertura"] - timedelta(days=2)
                est = esperado(loja, p, data0, peso_ref[c["codigo"]]) * dias_loja
                total += est
                fator = 1.4 if herdada else 1 - RESERVA_CD
                qtd = int(round(est * p["compra_fator"] * fator))
                if qtd > 0:
                    alocacoes[d_ent].append((loja["id"], p["sku"], qtd, "saldo_inicial" if herdada else "entrada_cd"))
            if not herdada:
                reserva[p["sku"]] = int(round(total * p["compra_fator"] * RESERVA_CD))

    # --- básicos: quatro semanas de cobertura na abertura da base ou da loja
    for p in (p for p in produtos if p["colecao"] == "BAS"):
        for loja in lojas:
            if loja["abertura"] > fim:
                continue
            d_ent = inicio if loja["abertura"] <= inicio else loja["abertura"] - timedelta(days=2)
            qtd = math.ceil(28 * esperado(loja, p, d_ent, peso_ref["BAS"]))
            alocacoes[d_ent].append((loja["id"], p["sku"], qtd,
                                     "saldo_inicial" if d_ent == inicio else "entrada_cd"))

    for d in _dias(inicio, fim):
        info = cal[d]
        ativos = [p for p in produtos if p["colecao"] == "BAS" or p["inicio"] <= d <= p["fim"]]
        pesos = [p["peso"] * (1.5 if em_liquidacao(p, d) else 1.0) for p in ativos]
        peso_total = sum(pesos)
        validas = [l for l in lojas if l["abertura"] <= d]

        for id_loja, sku, qtd, tipo in alocacoes.pop(d, []):
            entrada(d, id_loja, sku, qtd, tipo)
        for id_loja, sku, qtd in chegadas.pop(d, []):
            estoque[(id_loja, sku)] += qtd
        for r in retornos.pop(d, []):
            if not _loja_aberta(por_loja[r["loja"]], d, cal):
                if d < fim:
                    retornos[d + timedelta(days=1)].append(r)
                continue
            seq["dev"] += 1
            estoque[(r["loja"], r["sku"])] += r["qtd"]
            devolucoes.append((seq["dev"], d, r["loja"], r["cupom"], r["item"], r["vendedor"],
                               r["sku"], r["qtd"], r["valor"], r["custo"], r["motivo"]))

        # sobra de coleção encerrada vai para o outlet no dia seguinte ao fim (e o que
        # voltar depois, por devolução de cliente, vai no mesmo dia). Não usa sorteio:
        # vendas, metas e DRE ficam idênticas com ou sem esta regra.
        for (id_loja, sku), qtd in sorted(estoque.items()):
            if qtd > 0 and prod[sku]["fim"] is not None and d > prod[sku]["fim"]:
                estoque[(id_loja, sku)] = 0
                seq["outlet"] += 1
                outlet.append((seq["outlet"], d, id_loja, sku, qtd, prod[sku]["custo"] * qtd))

        if d.weekday() == 0:
            # reposição do CD: repõe até três semanas quando a cobertura cai abaixo de uma
            for p in ativos:
                if em_liquidacao(p, d):
                    continue
                basico = p["colecao"] == "BAS"
                esp = {l["id"]: esperado(l, p, d, peso_total) for l in validas}
                for loja in sorted(validas, key=lambda l: estoque[(l["id"], p["sku"])] / max(esp[l["id"]], 1e-9)):
                    e, atual = esp[loja["id"]], estoque[(loja["id"], p["sku"])]
                    if e <= 0 or atual >= 7 * e:
                        continue
                    qtd = math.ceil(21 * e) - atual
                    if not basico:
                        qtd = min(qtd, reserva[p["sku"]])
                        reserva[p["sku"]] -= max(qtd, 0)
                    if qtd > 0:
                        entrada(d, loja["id"], p["sku"], qtd, "entrada_cd")
            # transferência entre lojas: depois da reposição, quem ainda está com
            # menos de duas semanas é porque o CD não teve como cobrir
            for p in ativos:
                if p["colecao"] == "BAS" or em_liquidacao(p, d):
                    continue
                esp = {l["id"]: esperado(l, p, d, peso_total) for l in validas}
                receptoras = [l["id"] for l in validas if estoque[(l["id"], p["sku"])] < 2 * esp[l["id"]]]
                for rec in sorted(receptoras, key=lambda i: -esp[i]):
                    falta = math.ceil(21 * esp[rec]) - estoque[(rec, p["sku"])]
                    if falta < 2:
                        continue
                    melhor, sobra_melhor = None, 0
                    for l in validas:
                        doa = l["id"]
                        atual = estoque[(doa, p["sku"])]
                        sobra = atual - math.ceil(28 * esp[doa])
                        if doa != rec and atual >= 4 and atual > 35 * esp[doa] and sobra > sobra_melhor:
                            melhor, sobra_melhor = doa, sobra
                    if melhor is None:
                        continue
                    qtd = min(sobra_melhor, falta)
                    if qtd < 2:
                        continue
                    estoque[(melhor, p["sku"])] -= qtd
                    chegada = d + timedelta(days=rng.randint(2, 4))
                    chegadas[chegada].append((rec, p["sku"], qtd))
                    seq["transf"] += 1
                    transferencias.append((seq["transf"], p["sku"], qtd, melhor, rec, d,
                                           chegada if chegada <= fim else None))

        for loja in lojas:
            if not _loja_aberta(loja, d, cal):
                continue
            ativos_v = [v for v in equipe[loja["id"]] if _ativo(v, d)]
            if not ativos_v:
                continue
            pesos_v = [v["peso"] for v in ativos_v]
            acumulado, s = [], 0.0
            for p, w in zip(ativos, pesos):
                s += w * afinidade[(loja["id"], p["sku"])]
                acumulado.append(s)
            n_cupons = _poisson(rng, loja["base"] * _fator_dia(loja, d, cal))
            for _ in range(n_cupons):
                vend = rng.choices(ativos_v, weights=pesos_v)[0]
                forma = rng.choices(FORMAS, weights=PESO_FORMAS)[0]
                n_itens = rng.choices(ITENS_POR_CUPOM, weights=PESO_ITENS)[0]
                cupom, item = None, 0
                for _ in range(n_itens):
                    p = None
                    for _tentativa in range(3):
                        cand = rng.choices(ativos, cum_weights=acumulado)[0]
                        if estoque[(loja["id"], cand["sku"])] > 0:
                            p = cand
                            break
                        perdidas[(loja["id"], cand["sku"])] += 1
                    if p is None:
                        continue
                    chave = (loja["id"], p["sku"])
                    qtd = min(2 if rng.random() < CHANCE_DUAS_PECAS else 1, estoque[chave])
                    estoque[chave] -= qtd
                    desc_bp = _sortear_desconto(rng, p, d, info, vend, alvo_desconto, em_liquidacao)
                    bruto = p["preco"] * qtd
                    desconto = _pct(bruto, desc_bp)
                    liquido = bruto - desconto
                    custo = p["custo"] * qtd
                    if cupom is None:
                        seq["cupom"] += 1
                        cupom = seq["cupom"]
                    item += 1
                    vendas.append((cupom, item, d, loja["id"], vend["id"], p["sku"], qtd, p["preco"],
                                   desc_bp, bruto, desconto, liquido, custo, forma))
                    if rng.random() < CHANCE_DEVOLUCAO:
                        quando = d + timedelta(days=rng.randint(1, 30))
                        if quando <= fim:
                            retornos[quando].append({
                                "loja": loja["id"], "cupom": cupom, "item": item, "vendedor": vend["id"],
                                "sku": p["sku"], "qtd": qtd, "valor": liquido, "custo": custo,
                                "motivo": rng.choices(MOTIVOS_DEVOLUCAO, weights=PESO_MOTIVOS)[0]})

        if d == fim or (d + timedelta(days=1)).month != d.month:
            comp = _competencia(d)
            for (id_loja, sku), qtd in sorted(estoque.items()):
                if qtd > 0:
                    estoque_mensal.append((comp, id_loja, sku, qtd, prod[sku]["custo"] * qtd))

    return {"vendas": vendas, "devolucoes": devolucoes, "entradas": entradas,
            "transferencias": transferencias, "estoque_mensal": estoque_mensal, "outlet": outlet,
            "perdidas": perdidas, "reserva_final": dict(reserva)}


def _sortear_desconto(rng, p, d, info, vend, alvo_desconto, em_liquidacao):
    if em_liquidacao(p, d):
        return rng.choices((3000, 4000, 5000), weights=(40, 35, 25))[0]
    if info["evento"] in ("Black Friday", "Fim de semana Black Friday"):
        return 2000
    if (vend["id"] == alvo_desconto and DESCONTO_FORA["inicio"] <= d <= DESCONTO_FORA["fim"]
            and rng.random() < DESCONTO_FORA["chance"]):
        return rng.choice(DESCONTO_FORA["opcoes_bp"])
    r = rng.random()
    return 0 if r < 0.70 else (500 if r < 0.90 else 1000)


# ===================================================== metas, folha e DRE

def _agregar(sim):
    receita, custo, por_forma, por_vendedor = (defaultdict(int) for _ in range(4))
    for (cupom, item, d, loja, vend, sku, qtd, preco, bp, bruto, desc, liq, cst, forma) in sim["vendas"]:
        comp = _competencia(d)
        receita[(loja, comp)] += liq
        custo[(loja, comp)] += cst
        por_forma[(loja, comp, forma)] += liq
        por_vendedor[(vend, comp)] += liq
    devolvido, custo_dev = defaultdict(int), defaultdict(int)
    for (i, d, loja, cupom, item, vend, sku, qtd, valor, cst, motivo) in sim["devolucoes"]:
        comp = _competencia(d)
        devolvido[(loja, comp)] += valor
        custo_dev[(loja, comp)] += cst
        por_vendedor[(vend, comp)] -= valor
    return {"receita": receita, "custo": custo, "por_forma": por_forma,
            "por_vendedor": por_vendedor, "devolvido": devolvido, "custo_dev": custo_dev}


def _dias_ativos(v, mes, inicio, fim):
    ini = max(mes, v["adm"], inicio)
    fim_v = min(_fim_do_mes(mes), fim, v["desl"] or fim)
    return max(0, (fim_v - ini).days + 1)


def _montar_metas(rng, lojas, vendedores, agg, inicio, fim):
    metas = []
    for loja in lojas:
        abertura = loja["abertura"]
        for mes in _meses(inicio, fim):
            if _fim_do_mes(mes) < abertura:
                continue
            comp = _competencia(mes)
            real = agg["receita"][(loja["id"], comp)]
            if mes.year == inicio.year:
                meta = real * rng.uniform(0.95, 1.08)
            else:
                ano_ant = date(mes.year - 1, mes.month, 1)
                anterior = agg["receita"][(loja["id"], _competencia(ano_ant))]
                if abertura < ano_ant and anterior > 0:
                    meta = anterior * 1.08
                else:
                    # loja sem o mesmo mês cheio no ano anterior: média dessazonalizada dos meses cheios
                    cheios = [(m, agg["receita"][(loja["id"], _competencia(m))])
                              for m in _meses(inicio, date(inicio.year, 12, 31)) if m > abertura]
                    base = sum(v / FATOR_MES[m.month] for m, v in cheios) / max(len(cheios), 1)
                    meta = base * FATOR_MES[mes.month] * 1.08
            meta = int(round(meta / 100_00)) * 100_00
            if meta <= 0:
                continue
            equipe = [(v, _dias_ativos(v, mes, inicio, fim)) for v in vendedores if v["id_loja"] == loja["id"]]
            equipe = [(v, dias) for v, dias in equipe if dias > 0]
            pesos = [CARGOS[v["cargo"]][2] * dias for v, dias in equipe]
            total_peso, distribuido = sum(pesos), 0
            for i, ((v, _), w) in enumerate(zip(equipe, pesos)):
                parte = meta - distribuido if i == len(equipe) - 1 else int(round(meta * w / total_peso))
                distribuido += parte
                metas.append((comp, loja["id"], v["id"], parte))
    return metas


def _montar_folha(vendedores, agg, inicio, fim):
    folha = []
    for mes in _meses(inicio, fim):
        comp, dias_mes = _competencia(mes), _fim_do_mes(mes).day
        for v in vendedores:
            dias = _dias_ativos(v, mes, inicio, fim)
            if dias == 0:
                continue
            base = v["salario"] * REAJUSTE_SALARIO_2026 // 100 if mes.year >= 2026 else v["salario"]
            salario = _proporcional(base, dias, dias_mes)
            if v["cargo"] == "Gerente":
                liquido_loja = agg["receita"][(v["id_loja"], comp)] - agg["devolvido"][(v["id_loja"], comp)]
                comissao = _proporcional(_pct(max(liquido_loja, 0), v["comissao"]), dias, dias_mes)
            else:
                comissao = _pct(max(agg["por_vendedor"][(v["id"], comp)], 0), v["comissao"])
            folha.append((comp, v["id"], v["id_loja"], dias, salario, comissao))
    return folha


def _montar_lancamentos(rng, lojas, folha, agg, inicio, fim):
    lanc, seq = [], {"id": 0, "doc": 0}
    folha_loja = defaultdict(lambda: [0, 0, 0])  # salário, comissão, benefícios
    for comp, vend, loja, dias, sal, com in folha:
        ano, mes = map(int, comp.split("-"))
        dias_mes = _fim_do_mes(date(ano, mes, 1)).day
        f = folha_loja[(loja, comp)]
        f[0] += sal
        f[1] += com
        f[2] += _proporcional(BENEFICIOS_MES, dias, dias_mes)

    def lancar(d, loja, conta, historico, valor, prefixo):
        if valor == 0:
            return
        seq["id"] += 1
        seq["doc"] += 1
        lanc.append((seq["id"], d, _competencia(d), loja, conta, historico,
                     "%s-%06d" % (prefixo, seq["doc"]), valor))

    for mes in _meses(inicio, fim):
        comp, ultimo = _competencia(mes), _fim_do_mes(mes)
        rotulo = "%s/%d" % (NOMES_MES[mes.month], mes.year)
        for loja in lojas:
            if loja["abertura"] > ultimo:
                continue
            lj, chave = loja["id"], (loja["id"], comp)
            receita, devolvido = agg["receita"][chave], agg["devolvido"][chave]
            lancar(ultimo, lj, "1.1", "Vendas PDV " + rotulo, receita, "PDV")
            lancar(ultimo, lj, "1.2", "Devoluções PDV " + rotulo, -devolvido, "PDV")
            lancar(date(mes.year, mes.month, 20), lj, "1.3", "DAS Simples Nacional " + rotulo,
                   -_pct(receita - devolvido, IMPOSTO_BP), "DAS")
            lancar(ultimo, lj, "2.1", "Custo das vendas " + rotulo, -agg["custo"][chave], "CMV")
            lancar(ultimo, lj, "2.1", "Estorno de custo das devoluções " + rotulo, agg["custo_dev"][chave], "CMV")

            sal, com, ben = folha_loja[chave]
            lancar(ultimo, lj, "3.1", "Folha de salários " + rotulo, -sal, "FOL")
            lancar(ultimo, lj, "3.2", "Comissões " + rotulo, -com, "FOL")
            lancar(ultimo, lj, "3.3", "INSS, FGTS e provisões " + rotulo, -_pct(sal + com, ENCARGOS_BP), "FOL")
            lancar(ultimo, lj, "3.4", "Vale-transporte e refeição " + rotulo, -ben, "FOL")

            aluguel = loja["area"] * ALUGUEL_M2[loja["tipo"]]
            if mes.year >= 2026:
                aluguel = _proporcional(aluguel, REAJUSTE_ALUGUEL_2026, 1000)
            lancar(date(mes.year, mes.month, 10), lj, "4.1", "Aluguel " + rotulo, -aluguel, "BOL")
            if lj == ALUGUEL_DUPLICADO["loja"] and comp == ALUGUEL_DUPLICADO["competencia"]:
                original = lanc[-1]
                seq["id"] += 1
                lanc.append((seq["id"], date(mes.year, mes.month, 14)) + original[2:])
            if loja["tipo"] == "shopping":
                condominio = loja["area"] * CONDOMINIO_M2 + _pct(aluguel, FUNDO_PROMOCAO_BP)
                lancar(date(mes.year, mes.month, 10), lj, "4.2", "Condomínio e fundo de promoção " + rotulo,
                       -condominio, "BOL")
            verao = 1.25 if mes.month in (12, 1, 2, 3) else 1.0
            energia = int(round(loja["area"] * ENERGIA_M2 * verao * rng.uniform(0.9, 1.1)))
            lancar(date(mes.year, mes.month, 15), lj, "4.3", "Conta de energia " + rotulo, -energia, "NF")

            taxa = sum(_pct(agg["por_forma"][(lj, comp, f)], TAXA_CARTAO_BP[f]) for f in FORMAS)
            lancar(ultimo, lj, "5.1", "Taxas de adquirente " + rotulo, -taxa, "ADQ")
            lancar(date(mes.year, mes.month, 25), lj, "5.2", "Marketing local " + rotulo,
                   -(_pct(receita, MARKETING_BP) + MARKETING_FIXO), "NF")
            lancar(ultimo, lj, "6.1", "Rateio da sede " + rotulo, -RATEIO_SEDE.get(mes.year, RATEIO_SEDE[2026]), "RAT")
            if lj == REFORMA["loja"] and (mes.year, mes.month) == (REFORMA["inicio"].year, REFORMA["inicio"].month):
                lancar(REFORMA["fim"], lj, "6.2", "Reforma da loja", -REFORMA["custo"], "NF")
            elif rng.random() < 0.3:
                lancar(date(mes.year, mes.month, 18), lj, "6.2", "Manutenção " + rotulo,
                       -rng.randint(300, 1200) * 100, "NF")
    return lanc


# ======================================================== eventos plantados

def _reais(centavos):
    return round(centavos / 100, 2)


def liquidacao_ou_black_friday(d, sku):
    """True quando o desconto acima de 10% é permitido pela política."""
    cod = sku.split("-")[0]
    for c in COLECOES:
        if c[0] == cod:
            fim_col = _fim_do_mes(_somar_meses(c[2], MESES_COLECAO - 1))
            if (d.year, d.month) == (fim_col.year, fim_col.month):
                return True
    return _evento(d)[0] in ("Black Friday", "Fim de semana Black Friday")


def _montar_eventos(base, sim, agg, alvo_desconto, skus_compra, vendedores, inicio, fim):
    eventos = []
    receita = agg["receita"]

    def no_periodo(d):
        return inicio <= d <= fim

    def soma(loja, comps):
        return sum(receita[(loja, c)] for c in comps)

    abertura_l10 = [l[7] for l in LOJAS if l[0] == "L10"][0]
    if no_periodo(abertura_l10):
        primeiras = [v[2] for v in sim["vendas"] if v[3] == "L10"]
        eventos.append({
            "id": "E1", "titulo": "Loja nova em Piracicaba",
            "onde": {"loja": "L10", "abertura": abertura_l10.isoformat()},
            "o_que_aconteceu": "A L10 abriu em jul/2025. Até jun/2026 não tem mês do ano anterior para comparar.",
            "como_aparece": "No comparativo 2026 x 2025, a L10 só entra como loja comparável a partir de ago/2026 (jul/2025 foi mês parcial). Somar a L10 no total infla o crescimento da rede.",
            "numeros": {"primeira_venda": min(primeiras).isoformat() if primeiras else None,
                        "receita_2025": _reais(soma("L10", ["2025-%02d" % m for m in range(1, 13)]))}})

    if no_periodo(REFORMA["fim"]):
        comp = _competencia(REFORMA["inicio"])
        comp_ant = "%d-%02d" % (REFORMA["inicio"].year - 1, REFORMA["inicio"].month)
        eventos.append({
            "id": "E2", "titulo": "Reforma da loja Campinas Centro",
            "onde": {"loja": REFORMA["loja"], "periodo": [REFORMA["inicio"].isoformat(), REFORMA["fim"].isoformat()]},
            "o_que_aconteceu": "Loja fechada por duas semanas para reforma, com o custo lançado em Manutenção e reformas.",
            "como_aparece": "Dias sem venda em mar/2026, receita do mês abaixo de mar/2025 e da meta, e um lançamento grande na conta 6.2.",
            "numeros": {"dias_fechada": (REFORMA["fim"] - REFORMA["inicio"]).days + 1,
                        "receita_mes": _reais(receita[(REFORMA["loja"], comp)]),
                        "receita_mes_ano_anterior": _reais(receita[(REFORMA["loja"], comp_ant)]),
                        "custo_reforma": _reais(REFORMA["custo"])}})

    if no_periodo(date(2026, 8, 31)):
        gerentes = [v for v in vendedores if v["id_loja"] == SAIDA_GERENTE["loja"] and v["cargo"] == "Gerente"]
        r26 = soma(SAIDA_GERENTE["loja"], ["2026-06", "2026-07", "2026-08"])
        r25 = soma(SAIDA_GERENTE["loja"], ["2025-06", "2025-07", "2025-08"])
        eventos.append({
            "id": "E3", "titulo": "Saída da gerente em Sorocaba",
            "onde": {"loja": SAIDA_GERENTE["loja"], "saida": SAIDA_GERENTE["saida"].isoformat(),
                     "nova_gerente": SAIDA_GERENTE["entrada"].isoformat(),
                     "vendedor_saiu": [v["id"] for v in gerentes if v["desl"] == SAIDA_GERENTE["saida"]],
                     "vendedor_entrou": [v["id"] for v in gerentes if v["adm"] == SAIDA_GERENTE["entrada"]]},
            "o_que_aconteceu": "A gerente saiu no fim de mai/2026 e a substituta só chegou em 20/07. O movimento da loja caiu nesses meses e só começou a voltar em ago.",
            "como_aparece": "A L06 é a única loja comparável com queda forte de jun a ago/2026. Cruzando com a equipe, o período coincide com a loja sem gerente.",
            "numeros": {"receita_jun_ago_2026": _reais(r26), "receita_jun_ago_2025": _reais(r25),
                        "variacao_pct": round(100 * (r26 / r25 - 1), 1) if r25 else None}})

    if no_periodo(DESCONTO_FORA["inicio"]) and alvo_desconto:
        fora = [v for v in sim["vendas"] if v[8] > DESCONTO_MAXIMO_POLITICA_BP and v[4] == alvo_desconto
                and not liquidacao_ou_black_friday(v[2], v[5])]
        excedente = sum(v[10] - _pct(v[9], DESCONTO_MAXIMO_POLITICA_BP) for v in fora)
        eventos.append({
            "id": "E4", "titulo": "Desconto acima da política em Campinas Shopping",
            "onde": {"loja": DESCONTO_FORA["loja"], "vendedor": alvo_desconto,
                     "periodo": [DESCONTO_FORA["inicio"].isoformat(), DESCONTO_FORA["fim"].isoformat()]},
            "o_que_aconteceu": "Um vendedor deu de 15% a 25% de desconto em parte das vendas, fora de liquidação e de Black Friday. A política permite no máximo 10%.",
            "como_aparece": "Desconto médio do vendedor sobe de ago a out/2026 e a margem da loja cai. Filtrando desconto > 10% fora de liquidação, só esse vendedor aparece.",
            "numeros": {"itens_fora_da_politica": len(fora),
                        "desconto_total_desses_itens": _reais(sum(v[10] for v in fora)),
                        "desconto_acima_do_limite": _reais(excedente)}})

    por_doc = defaultdict(list)
    for l in base["fato_lancamento"]:
        por_doc[l[6]].append(l)
    repetidos = [ls for ls in por_doc.values() if len(ls) > 1]
    if repetidos:
        ls = repetidos[0]
        eventos.append({
            "id": "E5", "titulo": "Aluguel lançado em dobro em Santos",
            "onde": {"loja": ALUGUEL_DUPLICADO["loja"], "competencia": ALUGUEL_DUPLICADO["competencia"],
                     "documento": ls[0][6], "ids_lancamento": [l[0] for l in ls]},
            "o_que_aconteceu": "O boleto de aluguel de mai/2026 foi lançado duas vezes, com o mesmo documento, em datas diferentes.",
            "como_aparece": "Na DRE, Ocupação da L07 dobra o aluguel em mai/2026 e o resultado do mês cai. Na lista de lançamentos, o mesmo documento aparece duas vezes.",
            "numeros": {"valor_duplicado": _reais(-ls[0][7])}})

    vendido, comprado, ao_outlet, outlet_valor = (defaultdict(int) for _ in range(4))
    for v in sim["vendas"]:
        vendido[v[5]] += v[6]
    for dv in sim["devolucoes"]:
        vendido[dv[6]] -= dv[7]  # peça devolvida volta ao estoque e pode ser vendida de novo
    for e in sim["entradas"]:
        comprado[e[3]] += e[4]
    for _, _, _, sku, qtd, valor in sim["outlet"]:
        ao_outlet[sku] += qtd
        outlet_valor[sku] += valor
    inicio_colecao = {c[0]: c[2] for c in COLECOES}
    curta, longa = skus_compra["curta"], skus_compra["longa"]
    if no_periodo(inicio_colecao[COMPRA_CURTA["colecao"]]):
        eventos.append({
            "id": "E6", "titulo": "Peça mais desejada comprada de menos",
            "onde": {"sku": curta, "colecao": COMPRA_CURTA["colecao"]},
            "o_que_aconteceu": "A compra do SKU mais procurado da coleção cobriu menos da metade da demanda. O CD esgotou cedo e nenhuma loja tinha sobra para transferir.",
            "como_aparece": "Estoque zero em quase todas as lojas semanas depois do lançamento, enquanto o SKU continua entre os mais vendidos do período em que teve estoque. Transferência não resolve: falta na rede inteira.",
            "numeros": {"pecas_compradas": comprado[curta], "pecas_vendidas_liquidas": vendido[curta],
                        "procuras_sem_estoque": sum(q for (l, s), q in sim["perdidas"].items() if s == curta),
                        "transferencias": sum(1 for t in sim["transferencias"] if t[1] == curta)}})
    if no_periodo(inicio_colecao[COMPRA_LONGA["colecao"]]):
        eventos.append({
            "id": "E7", "titulo": "Peça de pouca saída comprada demais",
            "onde": {"sku": longa, "colecao": COMPRA_LONGA["colecao"]},
            "o_que_aconteceu": "O SKU de menor procura da coleção foi comprado em mais que o dobro do necessário. Menos da metade vendeu e a sobra foi para o outlet no fim da coleção.",
            "como_aparece": "Pior sell-through da base e a maior saída para o outlet em fev/2026, quando a coleção sai de venda.",
            "numeros": {"pecas_compradas": comprado[longa], "pecas_vendidas_liquidas": vendido[longa],
                        "pecas_para_outlet": ao_outlet[longa],
                        "valor_de_custo_para_outlet": _reais(outlet_valor[longa])}})

    # E8: curva de tamanho do jeans, vendas a preço cheio (fora de liquidação e Black Friday)
    categoria = {p[0]: p[2] for p in base["dim_produto"]}
    pecas = defaultdict(int)
    for v in base["fato_venda"]:
        if categoria[v[5]] == CATEGORIA_GRADE and not liquidacao_ou_black_friday(v[2], v[5]):
            pecas[v[14]] += v[6]
    total = sum(pecas.values())
    if total:
        real = {t: round(100 * pecas[t] / total, 1) for t in TAMANHOS}
        eventos.append({
            "id": "E8", "titulo": "Jeans vende tamanhos maiores que a grade de compra",
            "onde": {"categoria": CATEGORIA_GRADE},
            "o_que_aconteceu": "A rede compra todas as categorias com a mesma grade padrão (P 20%, M 35%, G 30%, GG 15%). O jeans vende muito mais G e GG do que isso.",
            "como_aparece": "Na curva de venda a preço cheio por tamanho, o jeans fica bem acima da grade padrão em G e GG e abaixo em P e M. A grade recomendada para a próxima compra corrige isso.",
            "numeros": {"curva_real_pct": real, "curva_padrao_pct": dict(zip(TAMANHOS, CURVA_PADRAO)),
                        "pecas_a_preco_cheio": total,
                        "g_mais_gg_real_pct": round(real["G"] + real["GG"], 1),
                        "g_mais_gg_padrao_pct": CURVA_PADRAO[2] + CURVA_PADRAO[3]}})
    return eventos


# ================================================================ entrada

def _com_tamanho(seed, vendas, produtos):
    """Acrescenta o tamanho a cada item vendido, com um gerador separado."""
    rng = random.Random(seed * 7919 + 17)
    categoria = {p["sku"]: p["categoria"] for p in produtos}
    saida = []
    for v in vendas:
        cat = categoria[v[5]]
        tam = "U" if cat == "Acessório" else rng.choices(TAMANHOS, weights=CURVAS[cat])[0]
        saida.append(v + (tam,))
    return saida


def gerar_base(seed=SEED_PADRAO, inicio=INICIO, fim=FIM):
    """Gera todas as tabelas e os eventos plantados. Não grava nada."""
    rng = random.Random(seed)
    lojas = _montar_lojas()
    cal = _montar_calendario(inicio, fim)
    produtos, colecoes, skus_compra = _montar_produtos(rng)
    vendedores, alvo_desconto = _montar_equipe(rng, lojas, inicio, fim)
    sim = _simular(rng, lojas, cal, produtos, colecoes, vendedores, alvo_desconto, inicio, fim)
    agg = _agregar(sim)
    metas = _montar_metas(rng, lojas, vendedores, agg, inicio, fim)
    folha = _montar_folha(vendedores, agg, inicio, fim)
    lancamentos = _montar_lancamentos(rng, lojas, folha, agg, inicio, fim)

    base = {
        "dim_loja": [(l["id"], l["nome"], l["cidade"], l["uf"], l["tipo"], l["area"], l["abertura"])
                     for l in lojas],
        "dim_vendedor": [(v["id"], v["nome"], v["id_loja"], v["cargo"], v["adm"], v["desl"],
                          v["salario"], v["comissao"]) for v in vendedores],
        "dim_produto": [(p["sku"], p["descricao"], p["categoria"], p["colecao"], p["inicio"], p["fim"],
                         p["preco"], p["custo"]) for p in produtos],
        "dim_calendario": _linhas_calendario(cal),
        "dim_conta": list(PLANO_CONTAS),
        "fato_venda": _com_tamanho(seed, sim["vendas"], produtos),
        "fato_devolucao": sim["devolucoes"],
        "fato_meta": metas,
        "fato_folha": folha,
        "fato_entrada_estoque": sim["entradas"],
        "fato_transferencia": sim["transferencias"],
        "fato_estoque_mensal": sim["estoque_mensal"],
        "fato_saida_outlet": sim["outlet"],
        "fato_lancamento": lancamentos,
    }
    eventos = _montar_eventos(base, sim, agg, alvo_desconto, skus_compra, vendedores, inicio, fim)
    return {"tabelas": base, "eventos": eventos, "seed": seed,
            "periodo": [inicio.isoformat(), fim.isoformat()]}


def _formatar(tipo, valor):
    if valor is None or valor == "":
        return ""
    if tipo == "m":
        sinal = "-" if valor < 0 else ""
        return "%s%d,%02d" % (sinal, abs(valor) // 100, abs(valor) % 100)
    if tipo == "p":
        return "%d,%04d" % (valor // 10000, valor % 10000)
    if tipo == "d":
        return valor.isoformat()
    return str(valor)


def escrever_base(resultado, destino):
    """Grava um CSV por tabela e o eventos_plantados.json."""
    pasta = Path(destino)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, linhas in resultado["tabelas"].items():
        spec = TABELAS[nome]
        with open(pasta / (nome + ".csv"), "w", newline="", encoding=ENCODING_CSV) as f:
            escritor = csv.writer(f, delimiter=DELIMITADOR)
            escritor.writerow([c for c, _ in spec])
            for linha in linhas:
                escritor.writerow([_formatar(t, v) for (_, t), v in zip(spec, linha)])
    resumo = {"empresa": EMPRESA, "seed": resultado["seed"], "periodo": resultado["periodo"],
              "linhas": {n: len(l) for n, l in resultado["tabelas"].items()},
              "eventos": resultado["eventos"]}
    with open(pasta / "eventos_plantados.json", "w", encoding="utf-8") as f:
        json.dump(resumo, f, indent=2, ensure_ascii=False)
    return pasta


def main():
    import sys
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else SEED_PADRAO
    destino = Path(__file__).resolve().parent.parent / "dados"
    resultado = gerar_base(seed)
    escrever_base(resultado, destino)
    for nome, linhas in resultado["tabelas"].items():
        print("%-22s %8d linhas" % (nome, len(linhas)))
    print("Eventos plantados:", ", ".join(e["id"] for e in resultado["eventos"]))
    print("Gravado em", destino)


if __name__ == "__main__":
    main()
