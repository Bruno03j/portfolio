"""
Monta carrossel.html (8 páginas de 1080 x 1350) a partir de resultados.json.
Depois: node render.js  ->  carrossel.pdf e png/pagina-NN.png
Mesmo visual dos episódios anteriores (CSS e formatação vêm de ../01-benford/build_carrossel.py).
Uso: python -I build_carrossel.py
"""
import importlib.util, json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("ep1", AQUI.parent / "01-benford" / "build_carrossel.py")
EP1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(EP1)
br, pct = EP1.br, EP1.pct
AZUL, AMARELO, CLARO, BRANCO, CORAL = EP1.AZUL, EP1.AMARELO, EP1.CLARO, EP1.BRANCO, EP1.CORAL

R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
Q = [R["quintos"][str(q)] for q in range(1, 6)]
T = R["tipos"]
TOTAL_PAG = 8
FONTE = (f"Fonte: CVM, dados abertos, DFP consolidada 2015–2025; {br(R['n'], 0)} balanços de {br(R['companhias'], 0)} companhias abertas, "
         "sem o setor financeiro e sem PL negativo. ROE do ano seguinte, mediana. Cálculo meu.")
QROT = ["1º", "2º", "3º", "4º", "5º"]


def pagina(n, corpo, fonte, classe=""):
    corpo = corpo.replace("R$ ", "R$&nbsp;")
    return f"""<section class="pg {classe}">
  <div class="grade"></div>
  <header><span class="serie">DO ARTIGO À PLANILHA · #4</span><span class="num">{n}/{TOTAL_PAG}</span></header>
  <div class="corpo">{corpo}</div>
  <footer><span class="fonte">{fonte}</span><span class="assin">Bruno Joaquim</span></footer>
</section>"""


def colunas(rotulos, valores, *, cores=None, ref=None, ref_rot="", w=940, h=520, fmt=lambda v: pct(v, 1), sub=None):
    """Colunas verticais com eixo em zero (aceita negativo); ref = linha tracejada; sub = 2ª linha do rótulo."""
    pad_l, pad_r, pad_t, pad_b = 20, 20, 90, 100 if sub else 60
    topo, base = max(max(valores), 0) * 1.18, min(min(valores), 0) * 6
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    y = lambda v: pad_t + ih * (topo - v) / (topo - base)
    bw = iw / len(valores)
    p = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">',
         f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{CLARO}" stroke-opacity=".7"/>']
    for i, (r, v) in enumerate(zip(rotulos, valores)):
        x = pad_l + i * bw + bw * .14
        cor = (cores or [BRANCO] * len(valores))[i]
        y0, y1 = sorted((y(0), y(v)))
        p.append(f'<rect x="{x:.1f}" y="{y0:.1f}" width="{bw * .72:.1f}" height="{max(y1 - y0, 2):.1f}" rx="4" fill="{cor}"/>')
        ty = y(v) - 14 if v >= 0 else y(v) + 40
        p.append(f'<text x="{x + bw * .36:.1f}" y="{ty:.1f}" text-anchor="middle" class="val" fill="{cor}">{fmt(v)}</text>')
        p.append(f'<text x="{x + bw * .36:.1f}" y="{h - (58 if sub else 18)}" text-anchor="middle" class="eixo">{r}</text>')
        if sub:
            p.append(f'<text x="{x + bw * .36:.1f}" y="{h - 18}" text-anchor="middle" class="eixo peq">{sub[i]}</text>')
    if ref is not None:
        p.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(ref):.1f}" y2="{y(ref):.1f}" stroke="{CORAL}" stroke-width="4" stroke-dasharray="14 10"/>')
        p.append(f'<line x1="{pad_l}" x2="{pad_l + 60}" y1="16" y2="16" stroke="{CORAL}" stroke-width="4" stroke-dasharray="14 10"/>'
                 f'<text x="{pad_l + 74}" y="24" class="eixo" style="fill:{CORAL}">{ref_rot}</text>')
    p.append("</svg>")
    return "".join(p)


def montar():
    roe = [q["roe_t1_mediana"] for q in Q]
    prej = [q["prejuizo_t1"] for q in Q]
    st = [q["st_at_mediana"] for q in Q]
    cor_q = [AMARELO] + [BRANCO] * 4
    ordem = ["I", "II", "III", "IV", "V", "VI"]
    pgs = []
    pgs.append(pagina(1, f"""
  <p class="olho">Capital de giro com dado público</p>
  <h1>Sobrar caixa não derrubou o lucro.<br><em>Faltar, sim.</em></h1>
  <p class="lead">Testei um estudo da Revista Contabilidade &amp; Finanças em {br(R['n'], 0)} balanços de companhias abertas, 2015 a 2024.</p>
  <div class="grafico">{colunas(QROT, roe, cores=cor_q, h=430, sub=["menos caixa", "", "", "", "mais caixa"])}</div>
  <p class="deslize">ROE do ano seguinte, por quinto de saldo de tesouraria. Deslize →</p>""", FONTE, "capa"))

    pgs.append(pagina(2, f"""
  <h2>Caixa parado custa?</h2>
  <p>A teoria diz que sim: dinheiro guardado rende pouco e puxa a rentabilidade para baixo. Mas quem tem pouco caixa paga juros caros e perde negócio.</p>
  <div class="caso"><span class="tag">Brasil · RCF · 2016</span>
    <p>Perobelli, Famá e Sacramento olharam <b>872 ações</b> da bolsa brasileira, trimestre a trimestre, de <b>1994 a 2013</b>.</p>
    <p>No texto, concluem que as empresas com <b>liquidez contábil em excesso</b> tiveram <b>menor retorno contábil</b> (ROE).</p></div>
  <p class="destaque">Refiz a pergunta com os balanços abertos da CVM.</p>""",
        "Fonte: Perobelli, Famá e Sacramento, Relações entre liquidez e retorno nas dimensões contábil e de mercado no Brasil, "
        "Revista Contabilidade & Finanças 27(71), 2016. DOI 10.1590/1808-057x201601530.", "compacta"))

    pgs.append(pagina(3, f"""
  <h2>A régua: <em>modelo Fleuriet</em></h2>
  <div class="caso"><span class="tag">NCG · necessidade de capital de giro</span><p>Clientes + estoques − fornecedores. O dinheiro <b>preso na operação</b>.</p></div>
  <div class="caso"><span class="tag">CCL · capital circulante líquido</span><p>Ativo circulante − passivo circulante. A <b>folga de longo prazo</b> que sobra para o giro.</p></div>
  <div class="caso"><span class="tag">ST · saldo de tesouraria</span><p>CCL − NCG. Positivo: <b>caixa sobrando</b>. Negativo: o giro depende de <b>dívida de curto prazo</b>.</p></div>
  <p class="nota">Dividi o saldo de tesouraria pelo ativo total e separei os balanços em 5 grupos iguais (quintos), do menor ao maior.</p>""",
        "Fontes: Fleuriet, Kehdy e Blanc, O modelo Fleuriet, 2003; contas da DFP: 1.01.03, 1.01.04, 2.01.02, 1.01 e 2.01.", "compacta"))

    pgs.append(pagina(4, f"""
  <h2>Do 2º ao 5º quinto, <em>o ROE quase não muda</em></h2>
  <p>ROE mediano do ano seguinte. Embaixo, o saldo de tesouraria típico de cada grupo, em % do ativo:</p>
  <div class="grafico">{colunas(QROT, roe, cores=cor_q, h=540, sub=[pct(s, 0) for s in st])}</div>
  <p>Quem guardou <b>{pct(st[4], 0)} do ativo</b> em caixa sobrando teve ROE de <b>{pct(roe[4], 1)}</b>. Quem tinha tesouraria perto de zero: <b>{pct(roe[2], 1)}</b>.</p>""", FONTE))

    pgs.append(pagina(5, f"""
  <h2>O risco está <em>na ponta de baixo</em></h2>
  <p>Parte das empresas com <b>prejuízo no ano seguinte</b>, por quinto de saldo de tesouraria:</p>
  <div class="grafico">{colunas(QROT, prej, cores=cor_q, h=500, fmt=lambda v: pct(v, 0), sub=["menos caixa", "", "", "", "mais caixa"])}</div>
  <p>No 1º quinto, o giro roda com dívida de curto prazo: <b>{pct(prej[0], 0)}</b> fecharam o ano seguinte no vermelho. Em todos os balanços: {pct(R['prejuizo_geral'], 0)}.</p>""", FONTE, "compacta"))

    pgs.append(pagina(6, f"""
  <h2>Os 6 tipos de Fleuriet</h2>
  <p>ROE mediano do ano seguinte por tipo de estrutura (sinais de CCL, NCG e ST):</p>
  <div class="grafico">{colunas(ordem, [T[t]['roe_t1_mediana'] for t in ordem], cores=[AMARELO if t == 'V' else BRANCO for t in ordem], h=500, sub=[T[t]['nome'].replace('Insatisfatória', 'Insatisf.') for t in ordem])}</div>
  <p>Tipo V, <b>"muito ruim"</b> (tudo negativo): ROE de <b>{pct(T['V']['roe_t1_mediana'], 1)}</b> e <b>{pct(T['V']['prejuizo_t1'], 0)}</b> com prejuízo. Mas é só {pct(T['V']['parte'], 1)} dos balanços.</p>""",
        FONTE, "compacta"))

    pgs.append(pagina(7, f"""
  <h2>O que o teste <em>não</em> faz</h2>
  <ul class="limites">
    <li><b>Não prova causa.</b> Prejuízo pode ser o que esvazia a tesouraria, e não o contrário.</li>
    <li><b>Não repete o estudo.</b> Uso ano a ano e medianas; o estudo usou trimestres, regressão e dados de mercado.</li>
    <li><b>Não vale para banco.</b> O setor financeiro ficou de fora, como no estudo.</li>
    <li><b>Não nomeia empresa.</b> Só agregados; a planilha usa o código CVM.</li>
  </ul>""", FONTE, "compacta"))

    pgs.append(pagina(8, f"""
  <h2>Confira você mesmo</h2>
  <p>Montei uma <b>planilha só com fórmulas do Excel</b> com os {br(R['n'], 0)} balanços. O Excel chega aos mesmos números do meu código em <b>15 de 15 conferências</b>.</p>
  <p class="pergunta">Na sua empresa, o caixa sobrando é <em>colchão ou dinheiro parado</em>?</p>
  <div class="cta">
    <p><b>Planilha, código e fontes</b><br>no meu perfil, em Destaque</p>
    <p class="nota">bruno03j.github.io/portfolio/serie</p>
  </div>""", "Série Do artigo à planilha · episódio 4: caixa sobrando.", "fim"))
    return pgs


CSS = EP1.CSS + """
.val { font: 700 34px "Space Grotesk", sans-serif }
.eixo.peq { font-size: 21px }
"""


def main():
    html = ("<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>Do artigo à planilha #4: caixa sobrando</title>"
            f"<style>{CSS}</style></head><body>" + "\n".join(montar()) + "</body></html>")
    (AQUI / "carrossel.html").write_text(html, encoding="utf-8")
    print("ok carrossel.html")


if __name__ == "__main__":
    main()
