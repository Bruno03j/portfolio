"""
Monta carrossel.html (10 páginas de 1080 x 1350) a partir de resultados.json.
Depois: node render.js  ->  carrossel.pdf e png/pagina-NN.png

Usa o mesmo visual do episódio 1 (CSS e formatação vêm de ../01-benford/build_carrossel.py).

Uso: python -I build_carrossel.py
"""

import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("ep1", AQUI.parent / "01-benford" / "build_carrossel.py")
EP1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(EP1)
br, pct = EP1.br, EP1.pct
AZUL, AZUL_ESC, AMARELO, CLARO, BRANCO, CORAL = EP1.AZUL, EP1.AZUL_ESC, EP1.AMARELO, EP1.CLARO, EP1.BRANCO, EP1.CORAL

R = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
NOT, RES, SEM = R["noticia"], R["resultado"], R["sem_2019_2020"]
ANOS = [str(a) for a in range(R["anos"][0], R["anos"][1] + 1)]
TOTAL_PAG = 10
FONTE_CVM = (f"Fonte: CVM, dados abertos, DFP de {R['anos'][0]} a {R['anos'][1]}: {br(R['observacoes'], 0)} balanços anuais de "
             f"{R['companhias']} companhias abertas, sem o setor financeiro. Cálculo meu.")


def pagina(n, corpo, fonte, classe=""):
    corpo = corpo.replace("R$ ", "R$&nbsp;")
    return f"""<section class="pg {classe}">
  <div class="grade"></div>
  <header><span class="serie">DO ARTIGO À PLANILHA · #2</span><span class="num">{n}/{TOTAL_PAG}</span></header>
  <div class="corpo">{corpo}</div>
  <footer><span class="fonte">{fonte}</span><span class="assin">Bruno Joaquim</span></footer>
</section>"""


def barras_duplas(itens, w=940):
    """Duas barras horizontais grandes: (rótulo, valor 0-1, cor)."""
    topo = max(v for _, v, _ in itens) * 1.12
    h_lin, partes = 128, []
    h = h_lin * len(itens)
    partes.append(f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">')
    for i, (rot, v, cor) in enumerate(itens):
        y0, larg = i * h_lin, (w - 200) * v / topo
        partes.append(f'<text x="0" y="{y0 + 32}" class="rot">{rot}</text>')
        partes.append(f'<rect x="0" y="{y0 + 46}" width="{larg:.1f}" height="58" rx="6" fill="{cor}"/>')
        partes.append(f'<text x="{larg + 18:.1f}" y="{y0 + 90}" class="grande" fill="{cor}">{pct(v, 1)}</text>')
    partes.append("</svg>")
    return "".join(partes)


def pares_por_ano(a, b, *, rot_a, rot_b, cor_a=CORAL, cor_b=BRANCO, fmt=lambda v: pct(v, 0), w=940, h=500, zero=0.0,
                  passo=0.05, rotulo_eixo=lambda v: pct(v, 0)):
    """Barras lado a lado por ano (a e b), com eixo começando em zero."""
    pad_l, pad_r, pad_t, pad_b = 80, 10, 20, 64
    lo = min(0, min(a + b))
    topo = max(a + b) * 1.15
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    y = lambda v: pad_t + ih - ih * (v - lo) / (topo - lo)
    bw = iw / len(a)
    partes = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">']
    v = lo - (lo % passo) if lo < 0 else 0
    while v <= topo + 1e-9:
        partes.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{CLARO}" stroke-opacity="{.7 if abs(v) < 1e-9 else .25}"/>'
                      f'<text x="{pad_l - 12}" y="{y(v) + 8:.1f}" text-anchor="end" class="eixo">{rotulo_eixo(v)}</text>')
        v += passo
    for i, (va, vb) in enumerate(zip(a, b)):
        x0 = pad_l + i * bw
        for j, (val, cor) in enumerate(((va, cor_a), (vb, cor_b))):
            xx = x0 + bw * (.1 + .41 * j)
            y1, y2 = sorted((y(val), y(0)))
            partes.append(f'<rect x="{xx:.1f}" y="{y1:.1f}" width="{bw * .38:.1f}" height="{max(y2 - y1, 2):.1f}" fill="{cor}" rx="3"/>')
        partes.append(f'<text x="{x0 + bw / 2:.1f}" y="{h - pad_b + 40}" text-anchor="middle" class="eixo">{ANOS[i][2:] if w < 600 else ANOS[i]}</text>')
    partes.append("</svg>")
    leg = (f'<div class="legenda"><span><i class="q" style="background:{cor_a}"></i>{rot_a}</span>'
           f'<span><i class="q" style="background:{cor_b}"></i>{rot_b}</span></div>')
    return leg + "".join(partes)


def montar():
    pa = R["por_ano"]
    prej = [pa[a]["resultado"]["sim"]["apos_prazo"] for a in ANOS]
    lucro = [pa[a]["resultado"]["nao"]["apos_prazo"] for a in ANOS]
    dif = [pa[a]["noticia"]["nao"]["dias_vs_esperada_media_w"] - pa[a]["noticia"]["sim"]["dias_vs_esperada_media_w"] for a in ANOS]
    d_ma = NOT["nao"]["dias_vs_esperada_media_w"] - NOT["sim"]["dias_vs_esperada_media_w"]
    d_ma_sem = SEM["noticia"]["nao"]["dias_vs_esperada_media_w"] - SEM["noticia"]["sim"]["dias_vs_esperada_media_w"]
    vezes = RES["sim"]["apos_prazo"] / RES["nao"]["apos_prazo"]
    med_p, med_l = RES["sim"]["dias_ate_entrega_mediana"], RES["nao"]["dias_ate_entrega_mediana"]
    reap = list(R["avisos"].values())[0]
    fin = R["fora"]["setor financeiro"]

    pgs = []
    pgs.append(pagina(1, f"""
  <p class="olho">Prazo do balanço com dado público</p>
  <h1>Teve prejuízo?<br><em>O balanço chega mais tarde.</em></h1>
  <p class="lead">Testei um estudo da RAE em {br(R['observacoes'], 0)} balanços anuais de {R['companhias']} companhias abertas, de {R['anos'][0]} a {R['anos'][1]}, com o dado aberto da CVM.</p>
  <div class="grafico">{barras_duplas([("Com prejuízo: entregaram depois do prazo", RES['sim']['apos_prazo'], CORAL), ("Sem prejuízo: entregaram depois do prazo", RES['nao']['apos_prazo'], BRANCO)])}</div>
  <p class="deslize">Deslize para o lado →</p>""", FONTE_CVM, "capa"))

    pgs.append(pagina(2, f"""
  <h2>Notícia ruim espera?</h2>
  <p>Em 1982, Givoly e Palmon mostraram que, nos EUA, empresas com <b>resultado ruim</b> divulgavam o balanço mais tarde.</p>
  <div class="caso"><span class="tag">Brasil · RAE · 2020</span>
    <p>Vivas, Ferreira e Costa testaram a ideia em <b>5.356 divulgações</b> de companhias da B3, de 2010 a 2016. Quem tinha boa notícia <b>antecipou</b>; nos balanços anuais, entre <b>4 e 5 dias</b>.</p></div>
  <p class="destaque">Será que continua assim? Refiz o teste com os anos <b>seguintes</b>.</p>""",
        "Fontes: Givoly e Palmon, The Accounting Review (1982); Vivas, Ferreira e Costa, RAE 60(5), 2020."))

    pgs.append(pagina(3, f"""
  <h2>Duas réguas de atraso</h2>
  <div class="caso"><span class="tag">1 · Prazo legal</span>
    <p>A companhia aberta tem <b>3 meses</b> depois do fim do ano para entregar o balanço à CVM: até <b>31 de março</b>.</p></div>
  <div class="caso"><span class="tag">2 · Data esperada</span>
    <p>É o <b>mesmo dia da semana</b> da entrega do ano anterior. Entregou na quinta, 12/03/2015? A data esperada é a quinta, <b>10/03/2016</b>.</p></div>
  <p class="nota">A régua 2 é a do estudo: mede se a empresa entregou antes ou depois do próprio costume, mesmo dentro do prazo.</p>""",
        "Fontes: Resolução CVM 80, art. 30, II, a (antes, Instrução CVM 480); Vivas, Ferreira e Costa (2020), com base em Bagnoli, Kross e Watts (2002)."))

    pgs.append(pagina(4, f"""
  <h2>Os dados: o que a CVM publica</h2>
  <p>Todo balanço anual entregue à CVM vira dado aberto, com a <b>data em que chegou</b> e cada reapresentação numa versão separada.</p>
  <ul class="limites ok">
    <li>Usei a <b>versão 1</b>: a data da entrega original.</li>
    <li><b>Boa notícia</b> = lucro maior que o do ano anterior, como no estudo.</li>
    <li>Fora: <b>{br(fin, 0)}</b> balanços do setor financeiro (bancos, seguros, securitização), que o estudo também tirou.</li>
  </ul>
  <p class="destaque">{br(R['observacoes'], 0)} balanços de {R['companhias']} companhias, de {R['anos'][0]} a {R['anos'][1]}.</p>""",
        FONTE_CVM + " Arquivos dfp_cia_aberta_AAAA.zip e cad_cia_aberta.csv."))

    pgs.append(pagina(5, f"""
  <h2>Prejuízo passa do prazo<br><em>{br(vezes, 1)} vezes mais</em></h2>
  <p>Balanços entregues depois do prazo legal, ano a ano:</p>
  <div class="grafico">{pares_por_ano(prej, lucro, rot_a="Com prejuízo", rot_b="Sem prejuízo")}</div>
  <p>Em <b>{R['anos_prejuizo_atrasa_mais']} de {len(ANOS)} anos</b>, quem teve prejuízo atrasou mais. No total, <b>{pct(RES['sim']['apos_prazo'], 1)}</b> contra <b>{pct(RES['nao']['apos_prazo'], 1)}</b>.</p>""",
        FONTE_CVM + " Prazo de 2019: 31/05/2020 (Deliberação CVM 849/2020)."))

    pgs.append(pagina(6, f"""
  <h2>Mesmo dentro do prazo,<br><em>chega depois</em></h2>
  <div class="dois">
    <div><p class="nota">Com prejuízo</p><p class="enorme" style="color:{CORAL}">{med_p:.0f}</p><p>dias do fim do ano até a entrega</p></div>
    <div><p class="nota">Sem prejuízo</p><p class="enorme">{med_l:.0f}</p><p>dias do fim do ano até a entrega</p></div>
  </div>
  <p>Na metade do caminho (mediana), quem teve prejuízo entregou <b>{med_p - med_l:.0f} dias depois</b>. O prazo é o mesmo para todos: 31 de março.</p>""",
        FONTE_CVM + " Mediana: metade das empresas entregou antes desse dia, metade depois."))

    pgs.append(pagina(7, f"""
  <h2>O estudo de 2020 <em>se repete</em></h2>
  <p>Contra a data esperada, quem teve <b>lucro menor</b> que no ano anterior entregou <b>{br(d_ma, 1)} dias mais tarde</b> que quem teve lucro maior. Nos balanços anuais, o estudo achou 4 a 5 dias.</p>
  <div class="grafico">{pares_por_ano([pa[a]['noticia']['nao']['dias_vs_esperada_media_w'] for a in ANOS], [pa[a]['noticia']['sim']['dias_vs_esperada_media_w'] for a in ANOS], rot_a="Lucro menor (má notícia)", rot_b="Lucro maior (boa notícia)", passo=10, rotulo_eixo=lambda v: f"{v:+.0f}".replace("+0", "0"), h=430)}</div>
  <p class="nota">Dias contra a data esperada (média aparada em 1% e 99%, como no estudo). Abaixo de zero = entregou antes. A má notícia saiu mais tarde em {R['anos_ma_dias_mais']} de {len(ANOS)} anos.</p>""",
        FONTE_CVM + " Método da data esperada: Vivas, Ferreira e Costa (2020)."))

    pgs.append(pagina(8, f"""
  <h2>E a pandemia?</h2>
  <p>Em 2020, a CVM deu <b>2 meses a mais</b> para o balanço de 2019. Quem usou a folga mudou a própria data esperada do ano seguinte.</p>
  <p>Por isso refiz a conta <b>sem 2019 e 2020</b>:</p>
  <ul class="limites ok">
    <li>Prejuízo depois do prazo: <b>{pct(SEM['resultado']['sim']['apos_prazo'], 1)}</b> contra <b>{pct(SEM['resultado']['nao']['apos_prazo'], 1)}</b>.</li>
    <li>Má notícia: <b>{br(d_ma_sem, 1)} dias</b> mais tarde que a boa, perto dos 2 a 4 dias do estudo com trimestres e anos juntos.</li>
  </ul>
  <p class="destaque">O sinal fica. O tamanho diminui.</p>""",
        "Fontes: Deliberação CVM 849/2020, itens I e III; " + FONTE_CVM[7:]))

    pgs.append(pagina(9, f"""
  <h2>O que o teste <em>não</em> faz</h2>
  <ul class="limites">
    <li><b>Não mostra a causa.</b> Prejuízo pode vir junto com auditoria mais longa, renegociação de dívida ou troca de diretoria.</li>
    <li><b>Não controla porte nem setor.</b> O estudo usou regressão com tamanho, rentabilidade e endividamento. Aqui é a comparação simples.</li>
    <li><b>Lucro de {br(reap, 0)} balanços vem da reapresentação.</b> A CVM só guarda a DRE da última versão; a data é sempre a original.</li>
    <li><b>Não acusa ninguém.</b> Atrasar dentro do prazo é legal.</li>
  </ul>""",
        "Fontes: Vivas, Ferreira e Costa (2020), seção de método; documentação dos dados abertos da CVM."))

    pgs.append(pagina(10, f"""
  <h2>Confira você mesmo</h2>
  <p>Montei uma <b>planilha só com fórmulas do Excel</b> com os {br(R['observacoes'], 0)} balanços: datas de entrega e lucro, nada calculado por fora. O Excel chega aos mesmos números do meu código em <b>62 conferências</b>.</p>
  <p class="pergunta">E na sua empresa, o fechamento <em>atrasa quando o mês foi ruim</em>?</p>
  <div class="cta">
    <p><b>Planilha, código e fontes</b><br>no meu perfil, em Destaque</p>
    <p class="nota">bruno03j.github.io/portfolio/serie</p>
    <p class="nota">Sem nome de companhia: só o código CVM, a data de entrega e o lucro, como estão no site da CVM.</p>
  </div>""",
        "Série Do artigo à planilha · episódio 2: o prazo do balanço.", "fim"))
    return pgs


CSS = EP1.CSS + f"""
.grande {{ font: 700 52px "Space Grotesk", sans-serif }}
.limites.ok li::before {{ content: "✓"; color: {AMARELO} }}
.dois {{ display: grid; grid-template-columns: 1fr 1fr; gap: 30px }}
.dois > div {{ background: {AZUL_ESC}; border-radius: 14px; padding: 28px 30px }}
.dois p {{ font-size: 30px }}
.dois .enorme {{ font: 700 150px/1 "Space Grotesk", sans-serif; margin: 10px 0 }}
"""


def main():
    html = ("<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>Do artigo à planilha #2: o prazo do balanço</title>"
            f"<style>{CSS}</style></head><body>" + "\n".join(montar()) + "</body></html>")
    (AQUI / "carrossel.html").write_text(html, encoding="utf-8")
    print("ok carrossel.html")


if __name__ == "__main__":
    main()
