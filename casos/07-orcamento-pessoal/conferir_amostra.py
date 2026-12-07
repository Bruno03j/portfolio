#!/usr/bin/env python3
"""
Conferência independente: relê alguns meses direto dos zips do Raio-X, com código separado
do extrair.py (sem reaproveitar nenhuma função dele), e compara com dados/orcamento_pessoal.csv.
Grava dados/conferencia_amostra.json, que a página mostra na qualidade do dado.

    python -I conferir_amostra.py <pasta com os raiox-AAAA-MM.zip>
"""
import csv
import io
import json
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MESES = ["2020-12", "2023-12", "2026-02", "2026-05"]
SIGLAS = ("UFMT", "UFMS", "UFG")


def valor(t):
    t = (t or "0").strip()
    return float(t.replace(".", "").replace(",", ".")) if "," in t else float(t or 0)


def main(pasta):
    base = {}
    with open(AQUI / "dados" / "orcamento_pessoal.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            k = (r["mes"], r["universidade"])
            base[k] = base.get(k, 0) + float(r["liquidado"].replace(",", "."))
    saida = []
    for m in MESES:
        z = zipfile.ZipFile(Path(pasta) / f"raiox-{m}.zip")
        nome = "orcamento-primario.csv" if "orcamento-primario.csv" in z.namelist() else "orcamento.csv"
        soma = dict.fromkeys(SIGLAS, 0.0)
        for r in csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="utf-8-sig")):
            sig = r.get("Órgão/Entidade - Sigla", r.get("orgao_sigla"))
            if sig not in soma:
                continue
            grupo = r.get("Grupo de Despesa", r.get("nome_grupo_natureza_despesa", ""))
            prim = r.get("Resultado Primário", r.get("nome_resultado_primario", ""))
            if "pessoal" in grupo.lower() and "financ" not in prim.lower():
                soma[sig] += valor(r.get("Despesa Liquidada (R$)", r.get("valor_despesas_liquidadas")))
        for s in SIGLAS:
            dif = soma[s] - base[(m, s)]
            assert abs(dif) < 0.01, (m, s, soma[s], base[(m, s)])
            saida.append({"mes": m, "universidade": s, "zip": round(soma[s], 2), "base": round(base[(m, s)], 2)})
    (AQUI / "dados" / "conferencia_amostra.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ok:", len(saida), "combinações de mês e universidade batem ao centavo")


if __name__ == "__main__":
    main(sys.argv[1])
