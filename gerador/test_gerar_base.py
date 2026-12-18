"""
Testes da base do portfólio. Rodar com:

    python -m unittest -v test_gerar_base

A base completa é gerada uma vez (uns 15 s) e todos os testes leem dela.
"""

import csv
import json
import math
import tempfile
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path

import gerar_base as g


def col(tabela, nome):
    return g.coluna(tabela, nome)


class TestReprodutibilidade(unittest.TestCase):
    """Período curto, para gerar várias vezes sem demorar."""

    FIM = date(2025, 2, 28)

    def test_mesmo_seed_mesma_base(self):
        a = g.gerar_base(seed=7, fim=self.FIM)
        b = g.gerar_base(seed=7, fim=self.FIM)
        self.assertEqual(a["tabelas"], b["tabelas"])

    def test_seed_diferente_base_diferente(self):
        a = g.gerar_base(seed=7, fim=self.FIM)
        b = g.gerar_base(seed=8, fim=self.FIM)
        self.assertNotEqual(a["tabelas"]["fato_venda"], b["tabelas"]["fato_venda"])

    def test_eventos_fora_do_periodo_nao_entram(self):
        ids = {e["id"] for e in g.gerar_base(seed=7, fim=self.FIM)["eventos"]}
        self.assertEqual(ids - {"E8"}, set())  # E8 (curva de tamanho) não depende de data


class TestBaseCompleta(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.res = g.gerar_base()
        cls.t = cls.res["tabelas"]
        cls.eventos = {e["id"]: e for e in cls.res["eventos"]}
        cls.lojas = {l[0]: l for l in cls.t["dim_loja"]}
        cls.vend = {v[0]: v for v in cls.t["dim_vendedor"]}

    # ------------------------------------------------------------- vendas
    def test_valores_do_item_fecham(self):
        for v in self.t["fato_venda"]:
            qtd, preco, bp, bruto, desc, liq = v[6:12]
            self.assertEqual(bruto, preco * qtd)
            self.assertEqual(desc, (bruto * bp + 5000) // 10000)
            self.assertEqual(liq, bruto - desc)

    def test_chave_cupom_item_unica(self):
        chaves = [(v[0], v[1]) for v in self.t["fato_venda"]]
        self.assertEqual(len(chaves), len(set(chaves)))

    def test_cupom_tem_uma_loja_data_vendedor_e_forma(self):
        cab = {}
        for v in self.t["fato_venda"]:
            info = (v[2], v[3], v[4], v[13])
            self.assertEqual(cab.setdefault(v[0], info), info)

    def test_venda_so_com_loja_aberta(self):
        reforma = (g.REFORMA["loja"], g.REFORMA["inicio"], g.REFORMA["fim"])
        for v in self.t["fato_venda"]:
            d, loja = v[2], self.lojas[v[3]]
            self.assertGreaterEqual(d, loja[6])
            self.assertNotIn((d.month, d.day), ((1, 1), (12, 25)))
            if loja[4] == "rua":
                self.assertNotEqual(d.weekday(), 6, "loja de rua vendeu em domingo")
            if v[3] == reforma[0]:
                self.assertFalse(reforma[1] <= d <= reforma[2], "venda durante a reforma")

    def test_vendedor_ativo_e_da_loja(self):
        for v in self.t["fato_venda"]:
            vd = self.vend[v[4]]
            self.assertEqual(vd[2], v[3])
            self.assertGreaterEqual(v[2], vd[4])
            if vd[5] is not None:
                self.assertLessEqual(v[2], vd[5])

    def test_desconto_acima_da_politica_so_no_vendedor_plantado(self):
        alvo = self.eventos["E4"]["onde"]["vendedor"]
        fora = [v for v in self.t["fato_venda"]
                if v[8] > g.DESCONTO_MAXIMO_POLITICA_BP and not g.liquidacao_ou_black_friday(v[2], v[5])]
        self.assertTrue(fora)
        for v in fora:
            self.assertEqual(v[4], alvo)
            self.assertTrue(g.DESCONTO_FORA["inicio"] <= v[2] <= g.DESCONTO_FORA["fim"])
        self.assertEqual(len(fora), self.eventos["E4"]["numeros"]["itens_fora_da_politica"])

    # ---------------------------------------------------------- devoluções
    def test_devolucao_bate_com_o_item_vendido(self):
        itens = {(v[0], v[1]): v for v in self.t["fato_venda"]}
        vistos = set()
        for dv in self.t["fato_devolucao"]:
            _, d, loja, cupom, item, vend, sku, qtd, valor, custo, _ = dv
            v = itens[(cupom, item)]
            self.assertNotIn((cupom, item), vistos, "item devolvido duas vezes")
            vistos.add((cupom, item))
            self.assertGreater(d, v[2])
            self.assertEqual((loja, vend, sku, qtd, valor, custo), (v[3], v[4], v[5], v[6], v[11], v[12]))

    # ------------------------------------------------------------- estoque
    def test_saldo_de_estoque_fecha_por_loja_e_sku(self):
        saldo = defaultdict(int)
        for e in self.t["fato_entrada_estoque"]:
            saldo[(e[2], e[3])] += e[4]
        for t in self.t["fato_transferencia"]:
            saldo[(t[3], t[1])] -= t[2]
            if t[6] is not None:
                saldo[(t[4], t[1])] += t[2]
        for v in self.t["fato_venda"]:
            saldo[(v[3], v[5])] -= v[6]
        for dv in self.t["fato_devolucao"]:
            saldo[(dv[2], dv[6])] += dv[7]
        for o in self.t["fato_saida_outlet"]:
            saldo[(o[2], o[3])] -= o[4]
        ultimo = g._competencia(g.FIM)
        final = defaultdict(int)
        for c, loja, sku, qtd, _ in self.t["fato_estoque_mensal"]:
            if c == ultimo:
                final[(loja, sku)] = qtd
        for chave in set(saldo) | set(final):
            self.assertEqual(saldo[chave], final[chave], chave)

    def test_colecao_encerrada_nao_fica_na_loja(self):
        fim = {p[0]: p[5] for p in self.t["dim_produto"]}
        for comp, loja, sku, qtd, _ in self.t["fato_estoque_mensal"]:
            if fim[sku] is not None:
                self.assertLessEqual(comp, g._competencia(fim[sku]), (comp, loja, sku, qtd))
        for o in self.t["fato_saida_outlet"]:
            self.assertGreater(o[1], fim[o[3]])
            self.assertGreater(o[4], 0)

    def test_transferencia_entre_lojas_diferentes(self):
        self.assertGreater(len(self.t["fato_transferencia"]), 50)
        for t in self.t["fato_transferencia"]:
            self.assertNotEqual(t[3], t[4])
            self.assertGreater(t[2], 0)

    # ----------------------------------------------------------------- DRE
    def test_receita_e_cmv_da_dre_batem_com_as_vendas(self):
        vendas, custo, dev, custo_dev = (defaultdict(int) for _ in range(4))
        for v in self.t["fato_venda"]:
            vendas[(v[3], g._competencia(v[2]))] += v[11]
            custo[(v[3], g._competencia(v[2]))] += v[12]
        for dv in self.t["fato_devolucao"]:
            dev[(dv[2], g._competencia(dv[1]))] += dv[8]
            custo_dev[(dv[2], g._competencia(dv[1]))] += dv[9]
        dre = defaultdict(int)
        for l in self.t["fato_lancamento"]:
            dre[(l[3], l[2], l[4])] += l[7]
        for (loja, comp), valor in vendas.items():
            self.assertEqual(dre[(loja, comp, "1.1")], valor)
            self.assertEqual(dre[(loja, comp, "1.2")], -dev[(loja, comp)])
            self.assertEqual(dre[(loja, comp, "2.1")], -custo[(loja, comp)] + custo_dev[(loja, comp)])

    def test_folha_bate_com_a_dre(self):
        folha = defaultdict(int)
        for comp, _, loja, _, sal, com in self.t["fato_folha"]:
            folha[(loja, comp, "3.1")] += sal
            folha[(loja, comp, "3.2")] += com
        dre = defaultdict(int)
        for l in self.t["fato_lancamento"]:
            if l[4] in ("3.1", "3.2"):
                dre[(l[3], l[2], l[4])] += l[7]
        for chave, valor in folha.items():
            self.assertEqual(dre[chave], -valor, chave)

    def test_lancamento_so_em_conta_do_plano(self):
        contas = {c[0] for c in self.t["dim_conta"]}
        for l in self.t["fato_lancamento"]:
            self.assertIn(l[4], contas)
            self.assertEqual(l[2], g._competencia(l[1]))

    def test_unico_documento_repetido_e_o_aluguel_plantado(self):
        por_doc = defaultdict(list)
        for l in self.t["fato_lancamento"]:
            por_doc[l[6]].append(l)
        repetidos = [ls for ls in por_doc.values() if len(ls) > 1]
        self.assertEqual(len(repetidos), 1)
        ls = repetidos[0]
        self.assertEqual(len(ls), 2)
        self.assertEqual({(l[3], l[2], l[4], l[7]) for l in ls},
                         {(g.ALUGUEL_DUPLICADO["loja"], g.ALUGUEL_DUPLICADO["competencia"], "4.1", ls[0][7])})

    # --------------------------------------------------------------- metas
    def test_meta_so_para_vendedor_ativo_no_mes(self):
        for comp, loja, vid, valor in self.t["fato_meta"]:
            vd = self.vend[vid]
            ano, mes = map(int, comp.split("-"))
            inicio_mes, fim_mes = date(ano, mes, 1), g._fim_do_mes(date(ano, mes, 1))
            self.assertEqual(vd[2], loja)
            self.assertLessEqual(vd[4], fim_mes)
            self.assertTrue(vd[5] is None or vd[5] >= inicio_mes)
            self.assertGreaterEqual(valor, 0)

    def test_meta_da_loja_e_redonda(self):
        por_loja = defaultdict(int)
        for comp, loja, _, valor in self.t["fato_meta"]:
            por_loja[(loja, comp)] += valor
        for valor in por_loja.values():
            self.assertEqual(valor % 100_00, 0)

    # ---------------------------------------------------------- calendário
    def test_semana_domingo_a_sabado(self):
        for linha in self.t["dim_calendario"]:
            inicio, fim = linha[8], linha[9]
            self.assertEqual(inicio.weekday(), 6)
            self.assertEqual(fim.weekday(), 5)
            self.assertTrue(inicio <= linha[0] <= fim)

    # ------------------------------------------------------------- eventos
    def test_todos_os_eventos_presentes(self):
        self.assertEqual(set(self.eventos), {"E%d" % i for i in range(1, 13)})

    def test_tamanho_valido_e_grade_do_jeans(self):
        cat = {p[0]: p[2] for p in self.t["dim_produto"]}
        for v in self.t["fato_venda"]:
            self.assertIn(v[14], ("U",) if cat[v[5]] == "Acessório" else g.TAMANHOS)
        e8 = self.eventos["E8"]["numeros"]
        self.assertGreater(e8["g_mais_gg_real_pct"], e8["g_mais_gg_padrao_pct"] + 15)

    def test_eventos_aparecem_nos_numeros(self):
        e2 = self.eventos["E2"]["numeros"]
        self.assertLess(e2["receita_mes"], 0.7 * e2["receita_mes_ano_anterior"])
        self.assertLess(self.eventos["E3"]["numeros"]["variacao_pct"], -5)
        e6 = self.eventos["E6"]["numeros"]
        self.assertGreater(e6["procuras_sem_estoque"], 0.3 * e6["pecas_compradas"])
        e7 = self.eventos["E7"]["numeros"]
        self.assertGreater(e7["pecas_para_outlet"], 0.3 * e7["pecas_compradas"])
        self.assertLess(e7["pecas_vendidas_liquidas"], 0.6 * e7["pecas_compradas"])

    def test_queda_da_l06_destoa_das_outras_lojas(self):
        rec = defaultdict(int)
        for v in self.t["fato_venda"]:
            if v[2].month in (6, 7, 8):
                rec[(v[3], v[2].year)] += v[11]
        comparaveis = [l for l in self.lojas if self.lojas[l][6] < date(2025, 1, 1)]
        variacao = {l: rec[(l, 2026)] / rec[(l, 2025)] - 1 for l in comparaveis}
        self.assertEqual(min(variacao, key=variacao.get), g.SAIDA_GERENTE["loja"])

    # ------------------------------------------------------ contas a pagar
    def _cp(self):
        return self.t["fato_conta_pagar"]

    def test_notas_de_loja_somam_o_lancamento(self):
        lanc, cp = defaultdict(int), defaultdict(int)
        for l in self.t["fato_lancamento"]:
            if l[4] in g.CONTAS_FORNECEDOR:
                lanc[l[6]] -= l[7]
        for t in self._cp():
            if t[13]:
                cp[t[13]] += t[11]
        self.assertEqual(dict(lanc), dict(cp))

    def test_notas_da_sede_somam_o_rateio(self):
        rateio, sede = defaultdict(int), defaultdict(int)
        for l in self.t["fato_lancamento"]:
            if l[4] == "6.1":
                rateio[l[2]] -= l[7]
        for t in self._cp():
            if t[4] == "SEDE":
                sede[t[3]] += t[11]
        self.assertEqual(dict(rateio), dict(sede))

    def test_mercadoria_bate_com_as_entradas_no_cd(self):
        custo = {p[0]: p[7] for p in self.t["dim_produto"]}
        entradas, cp = defaultdict(int), defaultdict(int)
        for e in self.t["fato_entrada_estoque"]:
            if e[5] == "entrada_cd":
                entradas[e[3]] += e[4] * custo[e[3]]
        e11 = self.eventos["E11"]["onde"]
        for t in self._cp():
            if t[4] == "CD":
                cp[t[7]] += t[11]
        cp[e11["sku"]] -= round(self.eventos["E11"]["numeros"]["valor_pago_a_mais"] * 100)
        self.assertEqual(dict(entradas), dict(cp))

    def test_alcada_e_datas(self):
        for t in self._cp():
            valor, aprov = t[11], t[12]
            esperado = g.ANALISTAS if valor <= g.ALCADA[0] else (("GER-FIN",) if valor <= g.ALCADA[1] else ("DIR",))
            self.assertIn(aprov, esperado, t)
            self.assertLessEqual(t[8], t[9])
            if t[10] is None:
                self.assertGreater(t[9], g.FIM)
            else:
                self.assertGreaterEqual(t[10], t[8])

    def test_titulos_repetidos_sao_so_o_aluguel_e_o_e11(self):
        por_nf = defaultdict(list)
        for t in self._cp():
            por_nf[(t[1], t[2])].append(t)
        repetidos = {k: ts for k, ts in por_nf.items() if len(ts) > 1}
        e11 = self.eventos["E11"]["onde"]
        aluguel = [k for k, ts in repetidos.items() if ts[0][4] == g.ALUGUEL_DUPLICADO["loja"] and ts[0][5] == "4.1"]
        self.assertEqual(len(aluguel), 1)
        self.assertEqual(set(repetidos), {aluguel[0], (e11["fornecedor"], e11["numero_nf"])})

    def test_fornecedor_de_fachada(self):
        e10 = self.eventos["E10"]
        ts = [t for t in self._cp() if t[1] == e10["onde"]["fornecedor"]]
        self.assertEqual(len(ts), len(g.FANTASMA["valores"]))
        self.assertEqual(sorted(t[2] for t in ts), ["%06d" % i for i in range(1, len(ts) + 1)])
        self.assertEqual({t[12] for t in ts}, {g.FANTASMA["aprovador"]})
        self.assertTrue(all(t[11] % 100_00 == 0 for t in ts))

    def test_notas_partidas_e_erro_de_digitacao(self):
        e9 = self.eventos["E9"]["numeros"]
        self.assertEqual(e9["notas"], sum(g.NOTAS_PARTIDAS["notas_por_servico"]))
        self.assertLess(e9["maior_nota"], e9["limite_da_alcada"])
        self.assertGreater(self.eventos["E12"]["numeros"]["razao_maior_segundo"], 20)

    def test_benford_sede_segue_e_pico_47_so_no_fin02(self):
        b1 = {d: math.log10(1 + 1 / d) for d in range(1, 10)}

        def digitos(v):
            s = str(v)  # centavos: os dois primeiros dígitos não mudam
            return int(s[0]), int(s[:2])

        sede = [digitos(t[11]) for t in self._cp() if t[4] == "SEDE" and t[11] >= 10_00]
        n = len(sede)
        mad = sum(abs(sum(1 for d, _ in sede if d == k) / n - p) for k, p in b1.items()) / 9
        self.assertLess(mad, 0.012)  # conformidade aceitável (Nigrini)

        def z47(aprov):
            ds = [digitos(t[11])[1] for t in self._cp() if t[12] == aprov and t[11] >= 10_00]
            n, p = len(ds), math.log10(1 + 1 / 47)
            o = ds.count(47) / n
            return (o - p - 1 / (2 * n)) / math.sqrt(p * (1 - p) / n)

        self.assertGreater(z47("FIN-02"), 1.96)
        self.assertLess(z47("FIN-01"), 1.96)

    # ------------------------------------------------------------- arquivos
    def test_csv_abre_com_cabecalho_e_linhas(self):
        with tempfile.TemporaryDirectory() as pasta:
            g.escrever_base(self.res, pasta)
            for nome, linhas in self.t.items():
                with open(Path(pasta) / (nome + ".csv"), encoding="utf-8-sig", newline="") as f:
                    lidas = list(csv.reader(f, delimiter=";"))
                self.assertEqual(lidas[0], [c for c, _ in g.TABELAS[nome]])
                self.assertEqual(len(lidas) - 1, len(linhas), nome)
            with open(Path(pasta) / "eventos_plantados.json", encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)["eventos"]), 12)

    def test_formato_brasileiro(self):
        self.assertEqual(g._formatar("m", 123456), "1234,56")
        self.assertEqual(g._formatar("m", -5), "-0,05")
        self.assertEqual(g._formatar("p", 1000), "0,1000")
        self.assertEqual(g._formatar("d", date(2026, 3, 2)), "2026-03-02")
        self.assertEqual(g._formatar("d", None), "")


if __name__ == "__main__":
    unittest.main()
