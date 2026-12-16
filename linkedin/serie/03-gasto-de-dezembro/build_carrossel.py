"""
Monta carrossel.html (8 páginas de 1080 x 1350) a partir de resultados.json e linhas.csv.
Depois: node render.js  ->  carrossel.pdf e png/pagina-NN.png
Mesmo visual dos episódios 1 e 2 (CSS e formatação vêm de ../01-benford/build_carrossel.py).
Uso: python -I build_carrossel.py
"""
import csv, importlib.util, json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("ep1", AQUI.parent / "01-benford" / "build_carrossel.py")
EP1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(EP1)
br, pct = EP1.br, EP1.pct
AZUL, AZUL_ESC, AMARELO, CLARO, BRANCO, CORAL = EP1.AZUL, EP1.AZUL_ESC, EP1.AMARELO, EP1.CLARO, EP1.BRANCO, EP1.CORAL

R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
L = list(csv.DictReader(open(AQUI / "linhas.csv", encoding="utf-8")))
ANOS = ["2020", "2021", "2022", "2023", "2025"]
INV = {a: R[f"Investimentos|{a}"] for a in ANOS}
DEZ_TOT = sum(INV[a]["empenhado_dez_bi"] for a in ANOS)
ANO_TOT = sum(INV[a]["empenhado_ano_bi"] for a in ANOS)
PARTE = DEZ_TOT / ANO_TOT
ACUM = {(int(r["ano"]), int(r["mes"])): float(r["empenhado_acum"]) for r in L if r["grupo"] == "Investimentos"}
COMPLETOS = (2020, 2021, 2022, 2023)
MESES = [sum(ACUM[(a, m)] - ACUM.get((a, m - 1), 0) for a in COMPLETOS) / sum(ACUM[(a, 12)] for a in COMPLETOS) for m in range(1, 13)]
TOTAL_PAG = 8
FONTE = ("Fonte: Raio-X da Administração Pública Federal (SEGES/MGI), orcamento.csv, grupo Investimentos, "
         "empenho do Executivo federal, sem despesa financeira. 2024 fora: faltam nov e dez no download. Cálculo meu.")


def pagina(n, corpo, fonte, classe=""):
    corpo = corpo.replace("R$ ", "R$&nbsp;")
    return f"""<section class="pg {classe}">
  <div class="grade"></div>
  <header><span class="serie">DO ARTIGO À PLANILHA · #3</span><span class="num">{n}/{TOTAL_PAG}</span></header>
  <div class="corpo">{corpo}</div>
  <footer><span class="fonte">{fonte}</span><span class="assin">Bruno Joaquim</span></footer>
</section>"""


def colunas(rotulos, valores, *, destaque=None, ref=None, ref_rot="", w=940, h=520, fmt=lambda v: pct(v, 0)):
    """Colunas verticais com eixo em zero; destaque = índices em amarelo; ref = linha tracejada."""
    pad_l, pad_r, pad_t, pad_b = 20, 20, 90, 60
    topo = max(valores) * 1.18
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    y = lambda v: pad_t + ih - ih * v / topo
    bw = iw / len(valores)
    p = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">',
         f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{CLARO}" stroke-opacity=".7"/>']
    for i, (r, v) in enumerate(zip(rotulos, valores)):
        x = pad_l + i * bw + bw * .14
        cor = AMARELO if destaque and i in destaque else BRANCO
        p.append(f'<rect x="{x:.1f}" y="{y(v):.1f}" width="{bw * .72:.1f}" height="{y(0) - y(v):.1f}" rx="4" fill="{cor}"/>')
        p.append(f'<text x="{x + bw * .36:.1f}" y="{y(v) - 14:.1f}" text-anchor="middle" class="val" fill="{cor}">{fmt(v)}</text>')
        p.append(f'<text x="{x + bw * .36:.1f}" y="{h - 18}" text-anchor="middle" class="eixo">{r}</text>')
    if ref is not None:
        p.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(ref):.1f}" y2="{y(ref):.1f}" stroke="{CORAL}" stroke-width="4" stroke-dasharray="14 10"/>')
        p.append(f'<line x1="{pad_l}" x2="{pad_l + 60}" y1="16" y2="16" stroke="{CORAL}" stroke-width="4" stroke-dasharray="14 10"/>'
                 f'<text x="{pad_l + 74}" y="24" class="eixo" style="fill:{CORAL}">{ref_rot}</text>')
    p.append("</svg>")
    return "".join(p)


def montar():
    parte = [INV[a]["parte_dez"] for a in ANOS]
    vezes = [INV[a]["vezes_mes_medio_jan_nov"] for a in ANOS]
    nliq = [INV[a]["nao_liquidado_no_ano"] for a in ANOS]
    pgs = []
    pgs.append(pagina(1, f"""
  <p class="olho">Orçamento federal com dado público</p>
  <h1>Dezembro leva<br><em>{pct(PARTE, 0)} do investimento</em> do ano.</h1>
  <p class="lead">Testei um estudo da American Economic Review no empenho de investimento do governo federal: 2020 a 2023 e 2025.</p>
  <div class="grafico">{colunas(ANOS, parte, destaque=range(5), ref=1/12, ref_rot="um mês qualquer: 8%", h=450)}</div>
  <p class="deslize">Deslize para o lado →</p>""", FONTE, "capa"))

    pgs.append(pagina(2, f"""
  <h2>Usar ou perder</h2>
  <p>No orçamento público, o dinheiro que não é comprometido até o fim do ano <b>volta</b>. O que isso faz com a compra?</p>
  <div class="caso"><span class="tag">EUA · AER · 2017</span>
    <p>Liebman e Mahoney olharam <b>14,6 milhões de contratos</b> federais de 2004 a 2009: <b>16,5%</b> do gasto saiu no último mês. Na última semana, <b>4,9 vezes</b> a média.</p>
    <p>Projetos de TI fechados na última semana tiveram de <b>2,2 a 5,6 vezes</b> mais chance de nota de qualidade baixa.</p></div>
  <p class="destaque">E no Brasil? Fui ver no dado aberto do governo federal.</p>""",
        "Fonte: Liebman e Mahoney, Do Expiring Budgets Lead to Wasteful Year-End Spending?, American Economic Review 107(11), 2017; versão NBER w19481, seções 1 e 3.", "compacta"))

    pgs.append(pagina(3, f"""
  <h2>Empenho: a promessa de pagar</h2>
  <div class="caso"><span class="tag">1 · Empenho</span><p>O órgão <b>reserva</b> o dinheiro para uma compra. É o compromisso.</p></div>
  <div class="caso"><span class="tag">2 · Liquidação</span><p>A obra ou o bem foi <b>entregue e conferido</b>. Só então o governo deve.</p></div>
  <div class="caso"><span class="tag">3 · Restos a pagar</span><p>Empenhou e não liquidou até 31/12? Vira <b>resto a pagar</b> e passa para o ano seguinte.</p></div>
  <p class="nota">Usei o Raio-X da Administração Pública Federal (SEGES/MGI): valor empenhado e liquidado, acumulado no ano, mês a mês.</p>""",
        "Fontes: Lei 4.320/1964, arts. 36, 58 e 63; Raio-X da APF, repositorio.dados.gov.br/seges/raio-x.", "compacta"))

    pgs.append(pagina(4, f"""
  <h2>Dezembro empenha <em>3 a 6 vezes</em> um mês comum</h2>
  <p>Empenho de dezembro dividido pela média de janeiro a novembro, só investimento:</p>
  <div class="grafico">{colunas(ANOS, vezes, destaque=range(5), ref=1, ref_rot="igual a um mês comum", fmt=lambda v: br(v, 1) + "x", h=520)}</div>
  <p>Somando os 5 anos: <b>R$ {br(DEZ_TOT, 1)} bilhões</b> empenhados em dezembro, de <b>R$ {br(ANO_TOT, 1)} bilhões</b> no ano.</p>""", FONTE))

    pgs.append(pagina(5, f"""
  <h2>O ano termina <em>correndo</em></h2>
  <p>Parte de cada mês no empenho anual de investimento, 2020 a 2023 somados:</p>
  <div class="grafico">{colunas(["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"], MESES, destaque=[11], h=560, fmt=lambda v: br(100*v, 0))}</div>
  <p class="nota">Números em %. Dezembro sozinho: {pct(MESES[11], 1)}. Janeiro: {pct(MESES[0], 1)}, porque o orçamento do ano ainda está começando.</p>""",
        FONTE.replace(" 2024 fora: faltam nov e dez no download.", " 2025 fora: faltam jan a jun no download.")))

    pgs.append(pagina(6, f"""
  <h2>Metade fica <em>para o ano que vem</em></h2>
  <p>Do investimento empenhado no ano, quanto <b>não foi liquidado</b> até 31/12 e virou resto a pagar:</p>
  <div class="grafico">{colunas(ANOS, nliq, destaque=range(5), h=470)}</div>
  <p>Em 2017, Aquino e Azevedo chamaram os restos a pagar de <b>"orçamento paralelo"</b>: gasto decidido num ano e feito em outro, longe da lei orçamentária.</p>""",
        "Fontes: " + FONTE[7:] + " Aquino e Azevedo, Revista de Administração Pública 51(4), 2017.", "compacta"))

    pgs.append(pagina(7, f"""
  <h2>O que o teste <em>não</em> faz</h2>
  <ul class="limites">
    <li><b>Não mede desperdício.</b> O estudo americano tinha nota de qualidade dos projetos. Aqui é só o calendário.</li>
    <li><b>Dezembro também tem motivo legítimo.</b> O governo segura parte do orçamento no ano e libera no fim.</li>
    <li><b>Só o Executivo federal.</b> Estados e prefeituras ficam de fora.</li>
    <li><b>Não acusa ninguém.</b> Empenhar em dezembro é legal.</li>
  </ul>""", "Fontes: Lei Complementar 101/2000, art. 9º (limitação de empenho); " + FONTE[7:], "compacta"))

    pgs.append(pagina(8, f"""
  <h2>Confira você mesmo</h2>
  <p>Montei uma <b>planilha só com fórmulas do Excel</b> com os valores do Raio-X. O Excel chega aos mesmos números do meu código em <b>15 de 15 conferências</b>.</p>
  <p class="pergunta">E na sua empresa, a verba que sobra <em>vira compra em dezembro</em>?</p>
  <div class="cta">
    <p><b>Planilha, código e fontes</b><br>no meu perfil, em Destaque</p>
    <p class="nota">bruno03j.github.io/portfolio/serie</p>
  </div>""", "Série Do artigo à planilha · episódio 3: o gasto de dezembro.", "fim"))
    return pgs


CSS = EP1.CSS + f"""
.val {{ font: 700 34px "Space Grotesk", sans-serif }}
"""

def main():
    html = ("<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>Do artigo à planilha #3: o gasto de dezembro</title>"
            f"<style>{CSS}</style></head><body>" + "\n".join(montar()) + "</body></html>")
    (AQUI / "carrossel.html").write_text(html, encoding="utf-8")
    print("ok carrossel.html", round(PARTE, 4), [round(m, 4) for m in MESES])

if __name__ == "__main__":
    main()
