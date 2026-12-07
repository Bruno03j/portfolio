#!/usr/bin/env python3
"""
Extrai o orçamento de pessoal e o quadro da UFMT, da UFMS e da UFG (mais o total de
pessoal de todas as universidades federais, para comparar) dos retratos mensais do
Raio-X da Administração Pública Federal (SEGES/MGI).

    python -I extrair.py <pasta com os raiox-AAAA-MM.zip>

Fonte: https://repositorio.dados.gov.br/seges/raio-x/ (um zip por mês, jan/2020 a mai/2026;
jun/2024 a jun/2025 não foram publicados).

O Raio-X mudou de formato em mar/2026:
- orçamento: orcamento.csv (até fev/2026, primário e financeiro) e orcamento-primario.csv
  (de mar/2026 em diante, só primário). Para a série ficar comparável, só entra o primário;
  o financeiro (contribuição patronal intraorçamentária) vai para financeiro_fora.csv;
- quadro: alocacao-servidores.csv (até fev/2026) e pessoal-forca-trabalho.csv novo
  (ativo permanente, de mar/2026 em diante);
- aposentadorias previstas: projecao-aposentadorias.csv e pessoal-previsao-aposentadorias.csv
  (fica só o retrato mais recente).

Grava em dados/ só totais, nenhum dado de pessoa.
"""

import csv
import glob
import io
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"
SIGLAS = ("UFMT", "UFMS", "UFG")
ATIVOS = {"4", "11", "13", "16"}  # elementos de despesa do pessoal ativo


def num(s):
    s = (s or "").strip()
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def ler(z, nome):
    if nome not in z.namelist():
        return []
    return csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="utf-8-sig", newline=""))


def g(r, *nomes):
    for n in nomes:
        if n in r:
            return r[n] or ""
    return ""


def elemento(e):
    return (e or "").split(" ")[0].strip().lstrip("0") or "0"


def universidade(nome):
    n = nome.upper()
    return n.startswith(("UNIVERSIDADE FEDERAL", "FUNDACAO UNIVERSIDADE FEDERAL", "FUNDAÇÃO UNIVERSIDADE FEDERAL",
                         "UNIVERSIDADE TECNOLOGICA FEDERAL", "UNIVERSIDADE TECNOLÓGICA FEDERAL"))


def main():
    zips = sorted(glob.glob(str(Path(sys.argv[1]) / "raiox-*.zip")))
    assert zips, "nenhum raiox-*.zip na pasta"
    orc = defaultdict(lambda: [0.0] * 5)        # (mês, sigla, elemento)
    fin = defaultdict(lambda: [0.0, 0.0])        # (mês, sigla): dotação e liquidado financeiros
    quadro = {}                                  # (mês, sigla): (fonte, servidores)
    univ = defaultdict(lambda: [0, 0.0, 0.0])    # (mês, sigla): servidores, liquidado pessoal, liquidado ativos
    perfil = defaultdict(int)
    forca_antiga = defaultdict(int)              # (mês, sigla): ativo permanente no formato antigo, para comparar as duas fontes
    apos, ref_apos = {}, None
    for zp in zips:
        mes = Path(zp).stem.replace("raiox-", "")
        z = zipfile.ZipFile(zp)
        novo = "orcamento-primario.csv" in z.namelist()
        for r in ler(z, "orcamento-primario.csv" if novo else "orcamento.csv"):
            grupo = g(r, "Grupo de Despesa", "nome_grupo_natureza_despesa").upper()
            if "PESSOAL" not in grupo:
                continue
            sig = g(r, "Órgão/Entidade - Sigla", "orgao_sigla")
            financeiro = "FINANC" in g(r, "Resultado Primário", "nome_resultado_primario").upper()
            vals = [num(g(r, a, b)) for a, b in (("Dotação Inicial (R$)", "valor_dotacao_inicial"),
                                                  ("Dotação Atualizada (R$)", "valor_dotacao_atualizada"),
                                                  ("Despesa Empenhada (R$)", "valor_despesas_empenhadas"),
                                                  ("Despesa Liquidada (R$)", "valor_despesas_liquidadas"),
                                                  ("Despesa Paga (R$)", "valor_despesas_pagas"))]
            el = elemento(g(r, "Elemento da Despesa", "codigo_elemento_despesa_natureza_despesa"))
            if sig in SIGLAS:
                if financeiro:
                    fin[(mes, sig)][0] += vals[1]
                    fin[(mes, sig)][1] += vals[3]
                else:
                    for i, v in enumerate(vals):
                        orc[(mes, sig, el)][i] += v
            if not financeiro and universidade(g(r, "Órgão/Entidade - Nome", "orgao_nome")):
                univ[(mes, sig)][1] += vals[3]
                if el in ATIVOS:
                    univ[(mes, sig)][2] += vals[3]
        for r in ler(z, "alocacao-servidores.csv"):
            n = int(num(r["quantidade_servidores_quadro_pessoal"]))
            if r["orgao_sigla"] in SIGLAS:
                quadro[(mes, r["orgao_sigla"])] = ("alocacao-servidores", n)
            if (mes, r["orgao_sigla"]) in univ:
                univ[(mes, r["orgao_sigla"])][0] = n
        for r in ler(z, "pessoal-forca-trabalho.csv"):
            if "Total de Servidores da Força de Trabalho" not in r:
                # formato antigo: o total vem do alocacao-servidores; o ativo permanente fica só para comparar as fontes
                if r.get("orgao_sigla") in SIGLAS and r.get("situacao_vinculo_servidor", "").upper() == "ATIVO PERMANENTE":
                    forca_antiga[(mes, r["orgao_sigla"])] += int(num(r["quantidade_forca_trabalho"]))
                continue
            sig = r["Órgão/Entidade - Sigla"]
            if not r["Situação Funcional"].lower().startswith("ativo perm"):
                continue
            n = int(num(r["Total de Servidores da Força de Trabalho"]))
            if sig in SIGLAS:
                f, ant = quadro.get((mes, sig), ("", 0))
                quadro[(mes, sig)] = ("forca-trabalho (ativo permanente)", (ant if f.startswith("forca") else 0) + n)
                doc = "magist" in (r["Carreira"] + " " + r["Cargo Efetivo"]).lower() or "professor" in r["Cargo Efetivo"].lower()
                perfil[(mes, sig, "Docentes" if doc else "Técnicos-administrativos", r["Faixa Etária"],
                        r["Abono de Permanência"], r["Gênero"])] += n
            if (mes, sig) in univ:
                univ[(mes, sig)][0] += n
        novo_ap = list(ler(z, "pessoal-previsao-aposentadorias.csv"))
        velho_ap = [] if novo_ap else list(ler(z, "projecao-aposentadorias.csv"))
        if novo_ap or velho_ap:
            apos, ref_apos = defaultdict(int), mes
            for r in novo_ap:
                if r["Órgão/Entidade - Sigla"] in SIGLAS:
                    apos[(r["Órgão/Entidade - Sigla"], str(int(num(r["Ano da Previsão da Aposentadoria"]))), r["Cargo Efetivo"],
                          r["Escolaridade do Cargo"])] += int(num(r["Total de Aposentadorias Previstas"]))
            for r in velho_ap:
                if r["orgao_sigla"] in SIGLAS:
                    apos[(r["orgao_sigla"], str(int(num(r["ano_aposentadoria"]))), r["cargo"], r["escolaridade_cargo"])] += \
                        int(num(r["quantidade_prevista"]))
        print(mes, "ok", "novo" if novo else "antigo", flush=True)

    ultimo_perfil = max(k[0] for k in perfil)

    def gravar(nome, cab, linhas):
        DADOS.mkdir(exist_ok=True)
        with open(DADOS / nome, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(cab)
            w.writerows(linhas)
        print(nome, len(linhas), "linhas")

    r2 = lambda v: ("%.2f" % v).replace(".", ",")
    gravar("orcamento_pessoal.csv", ["mes", "universidade", "elemento", "dotacao_inicial", "dotacao_atualizada", "empenhado", "liquidado", "pago"],
           [[m, s, e] + [r2(v) for v in vs] for (m, s, e), vs in sorted(orc.items())])
    gravar("financeiro_fora.csv", ["mes", "universidade", "dotacao_atualizada", "liquidado"],
           [[m, s, r2(d), r2(l)] for (m, s), (d, l) in sorted(fin.items())])
    gravar("quadro.csv", ["mes", "universidade", "servidores", "fonte"],
           [[m, s, n, f] for (m, s), (f, n) in sorted(quadro.items())])
    gravar("perfil.csv", ["mes", "universidade", "carreira", "faixa_etaria", "abono_permanencia", "genero", "servidores"],
           [list(k) + [v] for k, v in sorted(perfil.items()) if k[0] == ultimo_perfil])
    gravar("aposentadorias.csv", ["retrato", "universidade", "ano_previsto", "cargo", "escolaridade_cargo", "aposentadorias"],
           [[ref_apos] + list(k) + [v] for k, v in sorted(apos.items())])
    gravar("quadro_fontes.csv", ["mes", "universidade", "alocacao_servidores", "forca_trabalho_ativo_permanente"],
           [[m, s, quadro[(m, s)][1], n] for (m, s), n in sorted(forca_antiga.items()) if (m, s) in quadro])
    ultimo = max(m for m, _ in univ)
    gravar("universidades.csv", ["mes", "universidade", "servidores", "liquidado_pessoal", "liquidado_pessoal_ativos"],
           [[m, s, v[0], r2(v[1]), r2(v[2])] for (m, s), v in sorted(univ.items()) if m.endswith("-12") or m == ultimo])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
