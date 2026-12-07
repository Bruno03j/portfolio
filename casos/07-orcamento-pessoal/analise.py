#!/usr/bin/env python3
"""
Números do caso 07 a partir de dados/ (saída de extrair.py). Usado por build.py,
gerar_pbip.py e gerar_excel.py; rodado sozinho, imprime o resumo.

    python -I analise.py

Regras:
- só despesa primária do grupo Pessoal e encargos sociais (ver extrair.py);
- os valores do Raio-X são acumulados no ano: o liquidado do mês é a diferença para o mês
  anterior, e só existe quando o mês anterior foi publicado;
- projeção do ano = liquidado acumulado até o último mês / fatia média que esse mesmo mês
  teve no liquidado de dezembro, nos anos em que os dois foram publicados;
- custo por servidor ativo = liquidado dos elementos do pessoal ativo (4, 11, 13, 16) /
  servidores do quadro em dezembro.
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"
SIGLAS = ("UFMT", "UFMS", "UFG")
NOMES = {"UFMT": "Universidade Federal de Mato Grosso", "UFMS": "Universidade Federal de Mato Grosso do Sul",
         "UFG": "Universidade Federal de Goiás"}
ELEM = {"0": "A detalhar (só dotação)", "1": "Aposentadorias", "3": "Pensões", "4": "Contratação temporária",
        "7": "Previdência complementar", "11": "Salários e vantagens", "13": "Encargos patronais",
        "16": "Horas extras e adicionais", "91": "Sentenças judiciais", "92": "Despesas de anos anteriores",
        "94": "Indenizações trabalhistas", "96": "Ressarcimentos"}
GRUPO_ELEM = {"11": "Ativos", "4": "Ativos", "13": "Ativos", "16": "Ativos", "1": "Inativos e pensionistas",
              "3": "Inativos e pensionistas", "7": "Outros"}
ATIVOS = {"4", "11", "13", "16"}
C = ("dotacao_inicial", "dotacao_atualizada", "empenhado", "liquidado", "pago")


def ler(nome):
    with open(DADOS / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def n(s):
    return float(s.replace(",", ".")) if s else 0.0


def mes_anterior(m):
    a, mm = map(int, m.split("-"))
    return "%04d-%02d" % ((a, mm - 1) if mm > 1 else (a - 1, 12))


def calcular():
    orc = ler("orcamento_pessoal.csv")
    chaves = [(r["mes"], r["universidade"], r["elemento"]) for r in orc]
    assert len(chaves) == len(set(chaves)), "chave mês + universidade + elemento repetida"
    meses = sorted({r["mes"] for r in orc})
    serie = {s: {} for s in SIGLAS}
    for r in orc:
        t = serie[r["universidade"]].setdefault(r["mes"], dict.fromkeys(C, 0.0))
        for c in C:
            t[c] += n(r[c])
    res = {"fonte": "Raio-X da Administração Pública Federal (SEGES/MGI), retratos mensais de %s a %s" % (meses[0], meses[-1]),
           "meses": meses, "ultimo": meses[-1], "faltam": [], "u": {}}
    # meses não publicados entre o primeiro e o último
    m = meses[0]
    while m < meses[-1]:
        if m not in meses:
            res["faltam"].append(m)
        a, mm = map(int, m.split("-"))
        m = "%04d-%02d" % ((a, mm + 1) if mm < 12 else (a + 1, 1))
    quadro = defaultdict(dict)
    fonte_quadro = defaultdict(dict)
    for r in ler("quadro.csv"):
        quadro[r["universidade"]][r["mes"]] = int(r["servidores"])
        fonte_quadro[r["universidade"]][r["mes"]] = r["fonte"]
    fin = {(r["mes"], r["universidade"]): (n(r["dotacao_atualizada"]), n(r["liquidado"])) for r in ler("financeiro_fora.csv")}
    apos = defaultdict(lambda: defaultdict(int))
    ref_apos = None
    for r in ler("aposentadorias.csv"):
        apos[r["universidade"]][r["ano_previsto"]] += int(r["aposentadorias"])
        ref_apos = r["retrato"]
    perfil = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    mes_perfil = None
    for r in ler("perfil.csv"):
        for k in ("carreira", "faixa_etaria", "abono_permanencia"):
            perfil[r["universidade"]][k][r[k]] += int(r["servidores"])
        mes_perfil = r["mes"]

    for s in SIGLAS:
        se = serie[s]
        ult = max(se)
        fecha = {}
        for m in sorted(se):
            fecha[m[:4]] = m
        anos = {}
        for a, m in fecha.items():
            linhas = [r for r in orc if r["universidade"] == s and r["mes"] == m]
            comp = defaultdict(lambda: [0.0, 0.0])
            for r in linhas:
                k = ELEM.get(r["elemento"], "Outros")
                comp[k][0] += n(r["dotacao_atualizada"])
                comp[k][1] += n(r["liquidado"])
            ativos = sum(n(r["liquidado"]) for r in linhas if r["elemento"] in ATIVOS)
            inat = sum(n(r["liquidado"]) for r in linhas if r["elemento"] in ("1", "3"))
            anos[a] = {"mes": m, **{c: round(se[m][c], 2) for c in C},
                       "ativos": round(ativos, 2), "inativos": round(inat, 2),
                       "composicao": sorted([[k, round(d, 2), round(l, 2)] for k, (d, l) in comp.items()], key=lambda x: -x[2])}
        mensal = {}
        for m in sorted(se):
            if m.endswith("-01"):
                mensal[m] = round(se[m]["liquidado"], 2)
            elif mes_anterior(m) in se:
                mensal[m] = round(se[m]["liquidado"] - se[mes_anterior(m)]["liquidado"], 2)
        # projeção do último ano
        a, mm = ult.split("-")
        fatias = {str(y): se["%d-%s" % (y, mm)]["liquidado"] / se["%d-12" % y]["liquidado"]
                  for y in range(2020, int(a)) if "%d-%s" % (y, mm) in se and "%d-12" % y in se}
        fatia = sum(fatias.values()) / len(fatias)
        proj = se[ult]["liquidado"] / fatia
        dez = "%d-12" % (int(a) - 1)
        projecao = {"mes": ult, "liquidado_acum": round(se[ult]["liquidado"], 2), "fatias": {k: round(v, 6) for k, v in fatias.items()},
                    "fatia_media": round(fatia, 6), "projecao": round(proj, 2), "dotacao": round(se[ult]["dotacao_atualizada"], 2),
                    "empenhado": round(se[ult]["empenhado"], 2), "sobra": round(se[ult]["dotacao_atualizada"] - proj, 2),
                    "ano_anterior": round(se[dez]["liquidado"], 2), "crescimento": round(proj / se[dez]["liquidado"] - 1, 6),
                    "faixa": [round(se[ult]["liquidado"] / max(fatias.values()), 2), round(se[ult]["liquidado"] / min(fatias.values()), 2)]}
        # teste do método nos anos fechados: projeta cada ano com a média dos OUTROS anos e compara com dezembro
        teste = []
        for y, f in fatias.items():
            outras = [v for k, v in fatias.items() if k != y]
            p = se["%s-%s" % (y, mm)]["liquidado"] / (sum(outras) / len(outras))
            real = se["%s-12" % y]["liquidado"]
            teste.append({"ano": y, "projecao": round(p, 2), "realizado": round(real, 2), "erro": round(p / real - 1, 6)})
        projecao["teste"] = teste
        # quadro: dezembro de cada ano (ou o último mês)
        q = quadro[s]
        qfecha = {}
        for m in sorted(q):
            qfecha[m[:4]] = m
        variacao = {a_: {"mes": m, "servidores": q[m]} for a_, m in qfecha.items()}
        # qualidade do dado
        recuos = [m for m in sorted(se) if not m.endswith("-01") and mes_anterior(m) in se
                  and se[m]["liquidado"] < se[mes_anterior(m)]["liquidado"] - 0.5]
        emp_acima = [m for m in sorted(se) if se[m]["empenhado"] > se[m]["dotacao_atualizada"] + 0.5]
        liq_acima = [m for m in sorted(se) if se[m]["liquidado"] > se[m]["empenhado"] + 0.5]
        pago_acima = [m for m in sorted(se) if se[m]["pago"] > se[m]["liquidado"] + 0.5]
        troca = sorted(m for m in q if fonte_quadro[s][m].startswith("forca"))[0]
        p = perfil[s]
        tot_perfil = sum(p["carreira"].values())
        res["u"][s] = {
            "nome": NOMES[s], "serie": {m: {c: round(v, 2) for c, v in d.items()} for m, d in sorted(se.items())},
            "anos": anos, "mensal": mensal, "projecao": projecao,
            "quadro": dict(sorted(q.items())), "quadro_ano": variacao, "quadro_fonte": dict(sorted(fonte_quadro[s].items())),
            "aposentadorias": dict(sorted(apos[s].items())),
            "perfil": {k: dict(sorted(v.items())) for k, v in p.items()}, "perfil_total": tot_perfil,
            "abono_sim": p["abono_permanencia"].get("Sim", 0),
            "qualidade": {"recuos_liquidado": recuos, "empenhado_acima_dotacao": emp_acima, "liquidado_acima_empenhado": liq_acima,
                          "pago_acima_liquidado": pago_acima,
                          "financeiro_fev26": [round(x, 2) for x in fin.get(("2026-02", s), (0, 0))],
                          "troca_quadro": {"antes": [mes_anterior(troca), q.get(mes_anterior(troca))], "depois": [troca, q[troca]]}},
        }
    # as duas fontes do quadro nos meses em que existem juntas (até mai/2024): o ativo permanente fica abaixo da alocação
    if (DADOS / "quadro_fontes.csv").exists():
        qf = defaultdict(list)
        for r in ler("quadro_fontes.csv"):
            qf[r["universidade"]].append((r["mes"], int(r["alocacao_servidores"]), int(r["forca_trabalho_ativo_permanente"])))
        for s_, v in qf.items():
            difs = [a - f for _, a, f in v]
            res["u"][s_]["fontes"] = {"meses": len(v), "ultimo": v[-1][0], "alocacao": v[-1][1], "forca": v[-1][2],
                                      "dif_media": round(sum(difs) / len(difs), 1), "dif_min": min(difs), "dif_max": max(difs)}
    amostra = DADOS / "conferencia_amostra.json"
    res["amostra"] = json.loads(amostra.read_text(encoding="utf-8")) if amostra.exists() else []
    res["ref_aposentadorias"] = ref_apos
    res["mes_perfil"] = mes_perfil
    # comparação com todas as universidades federais: dezembro de 2025
    comp = []
    for r in ler("universidades.csv"):
        if r["mes"] == "2025-12" and int(r["servidores"]) > 300 and n(r["liquidado_pessoal_ativos"]) > 0:
            comp.append({"u": r["universidade"], "servidores": int(r["servidores"]),
                         "ativos": round(n(r["liquidado_pessoal_ativos"]), 2),
                         "custo": round(n(r["liquidado_pessoal_ativos"]) / int(r["servidores"]), 2)})
    comp.sort(key=lambda x: -x["custo"])
    res["comparacao"] = {"mes": "2025-12", "lista": comp}
    # 2023: universidades novas criadas a partir da UFG e da UFMT passam a ter quadro próprio.
    # Conferido em alocacao-servidores.csv dos retratos 2023-01, 2023-02, 2023-06 e 2023-07:
    # UFJ 0 -> 451 em fev/23; UFCAT 0 -> 412 e UFR 0 -> 375 em jul/23.
    res["desmembramentos"] = [
        {"u": "UFG", "mes": "2023-02", "nova": "UFJ", "nome": "Universidade Federal de Jataí", "servidores_nova": 451},
        {"u": "UFG", "mes": "2023-07", "nova": "UFCAT", "nome": "Universidade Federal de Catalão", "servidores_nova": 412},
        {"u": "UFMT", "mes": "2023-07", "nova": "UFR", "nome": "Universidade Federal de Rondonópolis", "servidores_nova": 375},
    ]
    for d in res["desmembramentos"]:
        q = quadro[d["u"]]
        d["antes"], d["depois"] = q[mes_anterior(d["mes"])], q[d["mes"]]
        # a queda no mês tem de ficar perto do quadro que a nova universidade recebeu
        assert abs((d["antes"] - d["depois"]) - d["servidores_nova"]) <= 10, d
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    r = calcular()
    mi = lambda v: ("%.1f mi" % (v / 1e6)).replace(".", ",")
    print(r["fonte"], "| faltam", len(r["faltam"]), "meses:", r["faltam"][0], "a", r["faltam"][-1])
    for s, d in r["u"].items():
        p = d["projecao"]
        print(f"\n{s}: projeção {p['mes']} liq {mi(p['liquidado_acum'])} fatia {p['fatia_media']:.4f} ({p['fatias']}) "
              f"proj {mi(p['projecao'])} dot {mi(p['dotacao'])} sobra {mi(p['sobra'])} cresc {p['crescimento']:+.1%} faixa {[mi(x) for x in p['faixa']]}")
        for a, x in d["anos"].items():
            print(f"  {a} {x['mes']} dot {mi(x['dotacao_atualizada'])} emp {mi(x['empenhado'])} liq {mi(x['liquidado'])} ativos {mi(x['ativos'])} inat {mi(x['inativos'])}")
        print("  quadro", {a: x["servidores"] for a, x in d["quadro_ano"].items()})
        print("  aposentadorias", d["aposentadorias"], "abono", d["abono_sim"], "de", d["perfil_total"], d["perfil"]["carreira"])
        print("  qualidade", d["qualidade"])
    pos = {x["u"]: i + 1 for i, x in enumerate(r["comparacao"]["lista"])}
    print("\ncomparação dez/25:", len(pos), {s: pos.get(s) for s in SIGLAS}, "UFR", r["ufr"])
