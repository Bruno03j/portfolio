"""
Monta carrossel.html (10 páginas de 1080 x 1350) a partir de resultados.json.
Depois: node render.js  ->  carrossel.pdf e png/pagina-NN.png

Uso: python -I build_carrossel.py
"""

import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
T = R["testes"]
ESP1 = {int(k): v for k, v in R["esperado_primeiro"].items()}
ESP2 = {int(k): v for k, v in R["esperado_dois"].items()}
MESES = [int(("%.6e" % (100 * 2 ** (m / 12)))[0]) for m in range(40)]  # R$ 100 dobrando por ano, mês a mês

AZUL, AZUL_ESC, AMARELO, CLARO, BRANCO, CORAL = "#1240e0", "#0b2fa8", "#ffc93c", "#d6e0ff", "#ffffff", "#ff8a65"


def br(x, casas=1):
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, casas=1):
    return br(100 * x, casas) + "%"


def grafico_digitos(obs, esp, *, chaves, w=940, h=520, destaque=(), rotulo_obs="Notas da base", topo=None,
                    mostrar_valor=True, legenda=True, linha=True, casas=None):
    """Barras = observado; pontos amarelos ligados = esperado pela Lei de Benford."""
    pad_l, pad_r, pad_t, pad_b = 70, 10, 20, 70
    topo = topo or max(max(obs[k] for k in chaves), max(esp[k] for k in chaves)) * 1.15
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    bw = iw / len(chaves)
    y = lambda v: pad_t + ih - ih * v / topo
    partes = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">']
    passo = 0.10 if topo > 0.35 else (0.05 if topo > 0.12 else (0.02 if topo > 0.05 else 0.01))
    v = 0
    while v <= topo + 1e-9:
        partes.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{CLARO}" stroke-opacity=".25"/>'
                      f'<text x="{pad_l - 12}" y="{y(v) + 8:.1f}" text-anchor="end" class="eixo">{round(v * 100)}%</text>')
        v += passo
    pts = []
    for i, k in enumerate(chaves):
        x0 = pad_l + i * bw
        cor = CORAL if k in destaque else BRANCO
        partes.append(f'<rect x="{x0 + bw * .16:.1f}" y="{y(obs[k]):.1f}" width="{bw * .68:.1f}" height="{ih - (y(obs[k]) - pad_t):.1f}" fill="{cor}" rx="4"/>')
        if mostrar_valor is True or (mostrar_valor and k in mostrar_valor):
            partes.append(f'<text x="{x0 + bw / 2:.1f}" y="{y(obs[k]) - 10:.1f}" text-anchor="middle" class="val">{pct(obs[k], casas if casas is not None else (0 if obs[k] >= .095 else 1))}</text>')
        partes.append(f'<text x="{x0 + bw / 2:.1f}" y="{h - pad_b + 42}" text-anchor="middle" class="dig">{k}</text>')
        pts.append((x0 + bw / 2, y(esp[k])))
    if linha:
        partes.append('<polyline fill="none" stroke="%s" stroke-width="5" points="%s"/>' % (AMARELO, " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)))
    for a, b in (pts if linha else []):
        partes.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="9" fill="{AMARELO}" stroke="{AZUL}" stroke-width="3"/>')
    partes.append("</svg>")
    texto_legenda = (f'<div class="legenda"><span><i class="q" style="background:{BRANCO}"></i>{rotulo_obs}</span>'
               + (f'<span><i class="c"></i>Esperado pela Lei de Benford</span>' if linha else '')
               + (f'<span><i class="q" style="background:{CORAL}"></i>Acima do esperado</span>' if destaque else "")
               + "</div>")
    return (texto_legenda if legenda else "") + "".join(partes)


def pagina(n, corpo, fonte, classe=""):
    corpo = corpo.replace("R$ ", "R$&nbsp;").replace("US$ ", "US$&nbsp;")
    return f"""<section class="pg {classe}">
  <div class="grade"></div>
  <header><span class="serie">DO ARTIGO À PLANILHA · #1</span><span class="num">{n}/10</span></header>
  <div class="corpo">{corpo}</div>
  <footer><span class="fonte">{fonte}</span><span class="assin">Bruno Joaquim</span></footer>
</section>"""


C = json.loads((AQUI / "cpgf_resultados.json").read_text(encoding="utf-8"))
FONTE_CPGF = "Fonte: Portal da Transparência, Cartão de Pagamento do Governo Federal, extratos de jan/2025 a out/2026. Cálculo meu."


def barras_valor(itens, w=940):
    """Barras horizontais de valor por tipo de transação."""
    topo = max(v for _, v, _ in itens)
    h_lin, partes = 112, []
    h = h_lin * len(itens)
    partes.append(f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">')
    for i, (rot, v, cor) in enumerate(itens):
        y0, larg = i * h_lin, (w - 20) * v / topo
        partes.append(f'<text x="0" y="{y0 + 30}" class="rot">{rot}</text>')
        partes.append(f'<rect x="0" y="{y0 + 44}" width="{larg:.1f}" height="46" rx="6" fill="{cor}"/>')
        dentro = larg > 360
        partes.append(f'<text x="{(larg - 16) if dentro else (larg + 14):.1f}" y="{y0 + 77}" text-anchor="{"end" if dentro else "start"}" '
                      f'class="valbar" fill="{AZUL if dentro else BRANCO}">R$&#160;{br(v / 1e6, 1)} mi ({br(100 * v / TOTAL, 0)}%)</text>')
    partes.append("</svg>")
    return "".join(partes)


def histograma_limite(faixas, limite, w=940, h=470):
    pad_l, pad_r, pad_t, pad_b = 70, 50, 50, 80
    chaves = sorted(int(k) for k in faixas)
    topo = max(faixas.values()) * 1.15
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    bw = iw / len(chaves)
    y = lambda v: pad_t + ih - ih * v / topo
    partes = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">']
    for v in range(0, int(topo) + 1, 100):
        partes.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{CLARO}" stroke-opacity=".25"/>'
                      f'<text x="{pad_l - 12}" y="{y(v) + 8:.1f}" text-anchor="end" class="eixo">{v}</text>')
    for i, k in enumerate(chaves):
        x0 = pad_l + i * bw
        cor = BRANCO if k + 100 <= limite else (AMARELO if k <= limite else CLARO)
        partes.append(f'<rect x="{x0 + bw * .1:.1f}" y="{y(faixas[str(k)]):.1f}" width="{bw * .8:.1f}" height="{ih - (y(faixas[str(k)]) - pad_t):.1f}" fill="{cor}" rx="3"/>')
        if i % 2 == 0:
            partes.append(f'<text x="{x0 + bw / 2:.1f}" y="{h - pad_b + 36}" text-anchor="middle" class="eixo">{br(k / 1000, 1)} mil</text>')
    xl = pad_l + iw * (limite - chaves[0]) / (chaves[-1] + 100 - chaves[0])
    partes.append(f'<line x1="{xl:.1f}" x2="{xl:.1f}" y1="{pad_t - 30}" y2="{pad_t + ih}" stroke="{CORAL}" stroke-width="5" stroke-dasharray="12 8"/>'
                  f'<text x="{xl + 12:.1f}" y="{pad_t - 8}" class="valbar" fill="{CORAL}">limite R$&#160;3.274,61</text>')
    partes.append("</svg>")
    leg = (f'<div class="legenda"><span><i class="q" style="background:{BRANCO}"></i>Compras abaixo do limite</span>'
           f'<span><i class="q" style="background:{AMARELO}"></i>Faixa que contém o limite</span>'
           f'<span><i class="q" style="background:{CLARO}"></i>Acima do limite</span></div>')
    return leg + "".join(partes)


TOTAL = sum(t["valor"] for t in C["tipos"])


def montar():
    tipos = {t["tipo"]: t for t in C["tipos"]}
    v_compra = sum(t["valor"] for t in C["tipos"] if t["tipo"].startswith(("COMPRA", "COMP ", "CPP")))
    v_saque = sum(t["valor"] for t in C["tipos"] if t["tipo"].startswith("SAQUE"))
    v_sig = tipos["Informações protegidas por sigilo"]["valor"]
    n_total = C["linhas"]
    comp, saq, c26 = C["compras"], C["saques"], C["compras_2026"]
    lim = C["perto_do_limite"]
    frac = C["mesmo_dia_mesmo_fornecedor_passa_limite"]
    o_comp = {int(k): v for k, v in comp["primeiro"].items()}
    o_saq = {int(k): v for k, v in saq["primeiro"].items()}
    redondos = [p for p in comp["picos"] if p["digitos"] % 10 == 0][:4]
    maior_redondo = max(redondos, key=lambda p: p["obs"] / p["esp"])
    um = dict(ESP1)

    pgs = []
    pgs.append(pagina(1, f"""
  <p class="olho">Lei de Benford com dado público</p>
  <h1>R$ {br(TOTAL / 1e6, 0)} milhões no cartão do governo.<br><em>Testei com uma lei de 1881.</em></h1>
  <p class="lead">{br(n_total, 0)} transações do Cartão de Pagamento do Governo Federal, de jan/2025 a out/2026. A lei passou nas compras, reprovou nos saques e mostrou onde o limite aperta.</p>
  <div class="capa-num">{"".join(f'<b data-d="{d}"></b>' for d in range(1, 10))}</div>
  <p class="deslize">Deslize para o lado →</p>""", FONTE_CPGF, "capa"))

    pgs.append(pagina(2, f"""
  <h2>Uma curiosidade de 1881</h2>
  <p>O astrônomo Simon Newcomb notou que as <b>primeiras páginas</b> das tábuas de logaritmo gastavam mais rápido que as últimas. As pessoas procuravam mais números começados por 1.</p>
  <p>Em 1938, Frank Benford conferiu em <b>mais de 20 mil números</b> de 20 tabelas: área de rios, beisebol, notícias de jornal. O padrão se repetia.</p>
  <div class="grafico">{grafico_digitos(um, ESP1, chaves=list(range(1, 10)), rotulo_obs="Chance de cada primeiro dígito, pela Lei de Benford", h=430, linha=False, casas=1)}</div>
  <p class="nota">Primeiro dígito do número. Fórmula: log₁₀(1 + 1/d).</p>""",
        "Fontes: Newcomb (1881); Benford (1938); Hill, Statistical Science (1995)."))

    pgs.append(pagina(3, f"""
  <h2>Por que o 1 ganha?</h2>
  <p>Imagine <b>R$ 100</b> rendendo até dobrar todo ano. Anote o saldo no fim de cada mês:</p>
  <div class="meses">{''.join(f'<span class="m d{d}">{d}</span>' for d in MESES)}</div>
  <p class="nota">Primeiro dígito do saldo nos 40 meses até passar de R$ 1.000: {MESES.count(1)} começam com 1, {MESES.count(2)} com 2, só {MESES.count(9)} com 9.</p>
  <p>Para sair do 1 e chegar ao 2, o valor precisa <b>dobrar</b>. Do 9 para o 10, basta subir <b>11%</b>. O número passa muito mais tempo começando com 1.</p>
  <p>Quando a base mistura valores de muitas fontes e de vários tamanhos, como compras de centenas de órgãos, o padrão aparece sozinho.</p>""",
        "Ideia do exemplo: Deckert, Myagkov e Ordeshook, Political Analysis (2011). Mistura de fontes: Hill (1995)."))

    pgs.append(pagina(4, f"""
  <h2>Onde a auditoria usa</h2>
  <div class="caso"><span class="tag">EUA · 1993</span>
    <p>Um gerente do Tesouro do Arizona emitiu <b>23 cheques</b>, quase todos logo abaixo de <b>US$ 100 mil</b>. Mais de 90% começavam com 7, 8 ou 9, o contrário da lei. Ele foi condenado.</p></div>
  <div class="caso"><span class="tag">Brasil · TCU</span>
    <p>Na reforma do aeroporto de Confins, os itens que a lei apontou somavam <b>70,7%</b> do orçamento de R$ 294,8 milhões e continham <b>86,7%</b> das reduções de preço feitas depois da auditoria do TCU.</p></div>
  <p class="destaque">A lei não diz quem errou. Ela diz <b>onde olhar primeiro</b>.</p>""",
        "Fontes: Nigrini, Journal of Accountancy (1999); Bugarin e Cunha, Revista do Serviço Público 68(4), 2017."))

    pgs.append(pagina(5, f"""
  <h2>Os dados: o cartão do governo federal</h2>
  <p>Serve para despesas pequenas e urgentes de <b>{C['orgaos']} órgãos</b>. Cada transação vai para o Portal da Transparência.</p>
  <div class="grafico">{barras_valor([("Compras", v_compra, BRANCO), ("Informações protegidas por sigilo", v_sig, CORAL), ("Saques em dinheiro", v_saque, AMARELO)])}</div>
  <p class="destaque"><b>{br(100 * v_sig / TOTAL, 0)}% do dinheiro</b> aparece só como sigilo. Nenhum teste enxerga o que não está publicado.</p>""",
        FONTE_CPGF))

    pgs.append(pagina(6, f"""
  <h2>Saques: reprovou.<br><em>E estava certo.</em></h2>
  <p>{br(saq['n'], 0)} saques. <b>{br(C['pct_redondo']['saque'], 1)}%</b> são valores redondos: o caixa eletrônico só entrega nota inteira, e R$ 100 e R$ 1.000 começam com 1.</p>
  <div class="grafico">{grafico_digitos(o_saq, ESP1, chaves=list(range(1, 10)), destaque={1}, rotulo_obs="Saques", h=420, mostrar_valor={1, 2})}</div>
  <p>Desvio médio de <b>{br(saq['mad1'], 3)}</b>: fora da lei. Valor escolhido por regra não segue Benford. Antes de testar, é preciso saber se o dado serve.</p>""",
        FONTE_CPGF + " Critério de dados aptos: Durtschi, Hillison e Pacini (2004)."))

    pgs.append(pagina(7, f"""
  <h2>Compras: passou</h2>
  <p>{br(comp['n'], 0)} compras de dezenas a milhares de reais, de centenas de unidades do governo.</p>
  <div class="grafico">{grafico_digitos(o_comp, ESP1, chaves=list(range(1, 10)), rotulo_obs="Compras", h=420, mostrar_valor=False)}</div>
  <p>Desvio médio de <b>{br(comp['mad1'], 4)}</b>: <b>aceitável</b> no critério de Nigrini (até 0,012). Olhando os dois primeiros dígitos, valores redondos aparecem demais: compras começando com <b>{maior_redondo['digitos']}</b> são {br(maior_redondo['obs'] / maior_redondo['esp'], 1)} vezes o esperado.</p>""",
        FONTE_CPGF + " Critério do desvio médio: Nigrini (2012)."))

    pgs.append(pagina(8, f"""
  <h2>O limite aparece nos dados</h2>
  <p>Em 2026, cada compra de pequeno vulto no cartão vai até <b>R$ 3.274,61</b>. Compras de 2026 por faixa de R$ 100:</p>
  <div class="grafico">{histograma_limite(lim['faixas_100'], C['limite_2026'])}</div>
  <p><b>{lim['200_abaixo']}</b> compras nos R$ 200 logo abaixo do limite, <b>{lim['200_acima']}</b> nos R$ 200 logo acima. E em <b>{br(frac['casos'], 0)} casos</b> a mesma pessoa comprou do mesmo fornecedor, no mesmo dia, em compras abaixo do limite que somadas passam dele.</p>""",
        FONTE_CPGF + " Limite: Portaria MF 1.344/2023, valores de 2026 na tabela da UFMG."))

    pgs.append(pagina(9, f"""
  <h2>O que a lei <em>não</em> faz</h2>
  <ul class="limites">
    <li><b>Não prova irregularidade.</b> O limite vale por item comprado: várias compras no mesmo dia podem ser legítimas. É a lista para conferir primeiro.</li>
    <li><b>Não vê o que está sob sigilo.</b> {br(100 * v_sig / TOTAL, 0)}% do valor ficou fora do teste.</li>
    <li><b>Não explica a causa.</b> Valor redondo pode ser preço tabelado. Só a nota fiscal diz.</li>
    <li><b>Fora do contexto, erra muito.</b> Em eleições simuladas, acusou fraude em 34% das limpas e deixou passar 60% das fraudadas.</li>
  </ul>""",
        "Fontes: Deckert, Myagkov e Ordeshook (2011); Nigrini (2012); Portaria MF 1.344/2023."))

    pgs.append(pagina(10, f"""
  <h2>Confira você mesmo</h2>
  <p>Os dados são abertos. Montei uma <b>planilha só com fórmulas do Excel</b>, sem programa meu no meio. Nas compras de 2026, o meu código e o Excel chegam ao mesmo desvio médio: <b>{br(c26['mad1'], 4)}</b>, e às mesmas {lim['200_abaixo']} compras logo abaixo do limite.</p>
  <p class="pergunta">E na sua empresa, alguém olha as compras <em>logo abaixo da alçada</em>?</p>
  <div class="cta">
    <p><b>Planilha, código e fontes</b><br>no meu perfil, em Destaque</p>
    <p class="nota">bruno03j.github.io/portfolio/serie</p>
    <p class="nota">Sem nome nem CPF de portador: só valores, datas e órgãos, como estão no Portal da Transparência.</p>
  </div>""",
        "Série Do artigo à planilha · episódio 1: Lei de Benford.", "fim"))
    return pgs


CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;600&display=swap');
@page {{ size: 1080px 1350px; margin: 0 }}
* {{ box-sizing: border-box; margin: 0 }}
body {{ background: #000 }}
.pg {{ width: 1080px; height: 1350px; position: relative; overflow: hidden; background: {AZUL}; color: {BRANCO};
      font: 400 34px/1.38 Inter, sans-serif; padding: 70px 70px 0; display: flex; flex-direction: column; page-break-after: always }}
.grade {{ position: absolute; inset: 0; background-image: linear-gradient({CLARO}14 2px, transparent 2px), linear-gradient(90deg, {CLARO}14 2px, transparent 2px);
         background-size: 108px 54px; pointer-events: none }}
header, footer {{ position: relative; display: flex; justify-content: space-between; font: 500 24px/1 "IBM Plex Mono", monospace; color: {CLARO} }}
header .num {{ color: {AMARELO} }}
.corpo {{ position: relative; flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 30px }}
footer {{ border-top: 2px solid {CLARO}55; padding: 22px 0 34px; font-size: 20px; line-height: 1.35; gap: 30px }}
footer .assin {{ white-space: nowrap; color: {BRANCO} }}
h1 {{ font: 700 84px/1.04 "Space Grotesk", sans-serif; letter-spacing: -1.5px }}
h2 {{ font: 700 62px/1.08 "Space Grotesk", sans-serif; letter-spacing: -1px }}
h3 {{ font: 700 34px/1 "Space Grotesk", sans-serif; color: {AMARELO}; margin-bottom: 6px }}
em {{ font-style: normal; color: {AMARELO} }}
b {{ font-weight: 600; color: {AMARELO} }}
.olho {{ font: 500 28px/1 "IBM Plex Mono", monospace; color: {AMARELO}; text-transform: uppercase; letter-spacing: 2px }}
.lead {{ font-size: 38px }}
.nota {{ font: 400 24px/1.4 "IBM Plex Mono", monospace; color: {CLARO} }}
.destaque {{ font: 700 40px/1.2 "Space Grotesk", sans-serif; border-left: 10px solid {AMARELO}; padding-left: 26px }}
.capa-num {{ display: flex; gap: 10px; align-items: flex-end; height: 170px }}
.capa-num {{ padding-bottom: 46px }}
.capa-num b {{ flex: 1; position: relative; color: {BRANCO}; background: {BRANCO}; border-radius: 6px; font: 700 34px/1 "Space Grotesk" }}
.capa-num b::after {{ content: attr(data-d); position: absolute; left: 0; right: 0; bottom: -44px; text-align: center; color: {BRANCO} }}
.capa-num b:nth-child(1) {{ height: 100%; background: {AMARELO} }} .capa-num b:nth-child(2) {{ height: 59% }} .capa-num b:nth-child(3) {{ height: 42% }}
.capa-num b:nth-child(4) {{ height: 32% }} .capa-num b:nth-child(5) {{ height: 26% }} .capa-num b:nth-child(6) {{ height: 22% }}
.capa-num b:nth-child(7) {{ height: 19% }} .capa-num b:nth-child(8) {{ height: 17% }} .capa-num b:nth-child(9) {{ height: 15% }}
.deslize {{ font: 500 30px/1 "IBM Plex Mono", monospace; color: {AMARELO}; text-align: right }}
.grafico svg {{ display: block; width: 100% ; height: auto }}
.eixo {{ font: 400 22px "IBM Plex Mono", monospace; fill: {CLARO} }}
.dig {{ font: 700 32px "Space Grotesk", sans-serif; fill: {BRANCO} }}
.rot {{ font: 500 30px Inter, sans-serif; fill: {BRANCO} }}
.valbar {{ font: 600 28px "IBM Plex Mono", monospace }}
.val {{ font: 500 22px "IBM Plex Mono", monospace; fill: {BRANCO} }}
.legenda {{ display: flex; flex-wrap: wrap; gap: 8px 28px; font: 400 24px/1.2 "IBM Plex Mono", monospace; color: {CLARO}; margin-bottom: 8px }}
.legenda i {{ display: inline-block; vertical-align: -3px; margin-right: 10px }}
.legenda .q {{ width: 24px; height: 24px; border-radius: 4px }}
.legenda .c {{ width: 24px; height: 24px; border-radius: 50%; background: {AMARELO} }}
.duplo {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px }}
.duplo .legenda {{ font-size: 18px; gap: 4px 14px }}
.duplo svg {{ width: 100%; height: auto }}
.duplo .dig {{ font-size: 26px }}
.meses {{ display: grid; grid-template-columns: repeat(10, 1fr); gap: 8px }}
.m {{ height: 62px; border-radius: 6px; display: flex; align-items: center; justify-content: center; font: 700 30px "Space Grotesk"; background: {AZUL_ESC}; border: 2px solid {CLARO}66 }}
.m.d1 {{ background: {AMARELO}; color: {AZUL}; border-color: {AMARELO} }}
.m.d2 {{ background: {BRANCO}; color: {AZUL}; border-color: {BRANCO} }}
.caso {{ background: {AZUL_ESC}; border-radius: 14px; padding: 26px 30px; border-left: 8px solid {AMARELO} }}
.caso p {{ font-size: 31px }}
.pg.compacta .caso {{ padding: 20px 28px }} .pg.compacta .caso p {{ font-size: 29px }} .pg.compacta .corpo {{ gap: 20px }} .pg.compacta h2 {{ font-size: 54px }}
.tag {{ display: inline-block; font: 500 22px/1 "IBM Plex Mono", monospace; color: {AZUL}; background: {AMARELO}; padding: 8px 12px; border-radius: 4px; margin-bottom: 14px; text-transform: uppercase }}
.limites {{ list-style: none; padding: 0; display: flex; flex-direction: column; gap: 22px }}
.limites li {{ font-size: 34px; padding-left: 40px; position: relative }}
.limites li::before {{ content: "✕"; position: absolute; left: 0; color: {CORAL}; font-weight: 700 }}
.pergunta {{ font: 700 50px/1.15 "Space Grotesk", sans-serif }}
.cta {{ background: {BRANCO}; color: {AZUL}; border-radius: 16px; padding: 34px 36px; display: flex; flex-direction: column; gap: 18px }}
.cta b {{ color: {AZUL} }}
.cta p {{ font: 500 34px/1.35 "IBM Plex Mono", monospace }}
.cta .nota {{ color: {AZUL}; font-size: 22px }}
"""


def main():
    html = ("<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>Do artigo à planilha #1: Lei de Benford no cartão do governo</title>"
            f"<style>{CSS}</style></head><body>" + "\n".join(montar()) + "</body></html>")
    (AQUI / "carrossel.html").write_text(html, encoding="utf-8")
    print("ok carrossel.html")


if __name__ == "__main__":
    main()
