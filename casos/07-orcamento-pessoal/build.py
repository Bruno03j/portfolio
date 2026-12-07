#!/usr/bin/env python3
"""
Monta o caso 07 (orçamento de pessoal) e confere tudo antes de gravar index.html.

    python -I build.py

Passos (os dados de dados/ vêm de extrair.py, rodado à parte sobre os zips do Raio-X):
1. analise.py: série, projeção, teste do método, quadro e comparação (com as conferências);
2. arvoredo.py: orçamento CLT 2026 da rede fictícia, com a DRE conferida contra a folha;
3. gerar_excel.py: conferencia.xlsx só com fórmulas; se o Excel estiver instalado, recalcula
   (recalcular.ps1) e compara com o Python ao centavo;
4. gerar_pbip.py: projeto do Power BI, medidas.dax e numeros_esperados.md;
5. index.html: painel.src.html com os dados e o componente de dicas.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import analise  # noqa: E402
import arvoredo  # noqa: E402
import gerar_excel  # noqa: E402
import gerar_pbip  # noqa: E402

GITHUB = "https://github.com/Bruno03j/portfolio/tree/main/casos/07-orcamento-pessoal"


def main():
    r = analise.calcular()
    arv = arvoredo.calcular()
    gerar_excel.gerar(r)
    if shutil.which("powershell"):
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(AQUI / "recalcular.ps1"),
                        str(gerar_excel.SAIDA)], check=True, capture_output=True)
        conf = gerar_excel.conferir(r)
        print("Excel = Python:", len(conf), "conferências")
    else:
        conf = []
        print("aviso: sem Excel, conferencia.xlsx não foi recalculada nem conferida")
    pbi = gerar_pbip.main()

    u = {}
    for s, d in r["u"].items():
        u[s] = {k: d[k] for k in ("nome", "serie", "mensal", "projecao", "quadro", "quadro_ano", "quadro_fonte", "aposentadorias",
                                  "perfil_total", "abono_sim", "qualidade", "fontes") if k in d}
        u[s]["anos"] = {a: {k: x[k] for k in ("mes", "ativos", "inativos", "composicao")} for a, x in d["anos"].items()}
    dados = {
        "ultimo": r["ultimo"], "meses": r["meses"], "faltam": r["faltam"], "ref_aposentadorias": r["ref_aposentadorias"],
        "u": u, "comparacao": r["comparacao"], "desmembramentos": r["desmembramentos"],
        "arv": {k: arv[k] for k in ("lojas", "meses", "contas", "orcado", "realizado", "movimento", "nomes_loja", "meta", "vendas")},
        "pbi": {k: pbi[k] for k in ("tabelas", "medidas", "paginas", "visuais", "lista_medidas")},
        "github": GITHUB, "excel_ok": len(conf), "amostra": r["amostra"],
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    comum = AQUI.parent / "comum"
    html = ((AQUI / "painel.src.html").read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    assert "/*DADOS*/" not in html and "/*DICA_" not in html
    (AQUI / "index.html").write_text(html, encoding="utf-8")
    print("index.html: %.0f KB" % ((AQUI / "index.html").stat().st_size / 1024))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
