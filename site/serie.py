"""
Aba da série "Do artigo à planilha" no site (chamado pelo build.py):

- docs/serie/index.html: lista de episódios (é o link do perfil no LinkedIn, seção Em destaque);
- docs/serie/NN-.../index.html: cada episódio, com resultados, planilha, carrossel, método e fontes;
- docs/serie/NN-.../: planilha, carrossel em PDF e as páginas do carrossel em PNG.

Os números saem dos JSON de cada episódio (linkedin/serie/NN-.../), nunca digitados aqui.
A série usa dado público: só agregados, sem nome nem CPF de pessoa.
"""

import json
import shutil
from html import escape as e
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
SERIE = RAIZ / "linkedin" / "serie"
NOME = "Do artigo à planilha"


def br(x, casas=1):
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#0a0d18);--ink:light-dark(#0b0f1a,#f2f4fa);--panel:light-dark(#eef2ff,#141a2e);--line:light-dark(#b9c4e8,#34406a);--acc:light-dark(#1240e0,#8aa6ff);--ok:light-dark(#08703a,#4cc77a);--alerta:light-dark(#b3261e,#ff8a65);--strip:#1240e0;--sans:"Inter",system-ui,sans-serif}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 var(--sans);overflow-x:clip}
h1,h2,h3{font-family:"Space Grotesk",var(--sans);letter-spacing:-.02em;margin:0}
h1{font-size:clamp(32px,4vw,50px);line-height:1.06;font-weight:700;text-wrap:balance}
h2{font-size:clamp(25px,2.6vw,32px);line-height:1.15;font-weight:600;margin-bottom:12px}
h3{font-size:clamp(20px,1.8vw,24px);line-height:1.2;font-weight:600}
p{margin:0 0 12px}
a{color:inherit}
.band{padding-block:clamp(26px,3.5vw,48px);padding-inline:max(5vw,16px)}
.wrap{max-width:1180px;margin:0 auto}
.volta{display:block;background:#0b1a66;color:#fff;font:600 16px/1.4 var(--sans);padding:10px max(5vw,16px);text-decoration:none}
.volta:hover{text-decoration:underline}
.strip{background:var(--strip);color:#fff}
.olho{font:600 16px/1.3 var(--sans);color:#ffc93c;margin-bottom:12px;letter-spacing:.02em}
.sub{font-size:19px;margin:16px 0 22px;max-width:38em}
.acoes{display:flex;flex-wrap:wrap;gap:10px}
.bt{display:inline-flex;flex-direction:column;justify-content:center;min-height:50px;padding:8px 18px;border-radius:8px;font-weight:700;font-size:17px;line-height:1.25;text-decoration:none}
.bt small{font-weight:400;font-size:14px}
.bt.cheio{background:#fff;color:#0b1a66}
.bt.cheio:hover{background:#dfe6ff}
.bt.vazado{border:2px solid #fff;color:#fff}
.bt.vazado:hover{background:rgba(255,255,255,.12)}
a:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.strip a:focus-visible{outline-color:#fff}
.sec{border-bottom:1px solid var(--line)}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.card{background:var(--panel);border:1px solid var(--line);border-top:5px solid var(--acc);border-radius:0 0 10px 10px;padding:16px 18px}
.card.alerta{border-top-color:var(--alerta)}
.card.ok{border-top-color:var(--ok)}
.card .rot{font-size:16px;font-weight:700}
.card .num{font-family:"Space Grotesk",var(--sans);font-size:clamp(34px,3.4vw,44px);font-weight:700;line-height:1.1;margin:6px 0}
.card p{font-size:16px;margin:0}
.legenda,.fonte{font-size:15px;margin:14px 0 0}
.legenda{display:flex;flex-wrap:wrap;gap:4px 20px}
.legenda i{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:6px;vertical-align:-2px}
.fonte{border-top:1px solid var(--line);padding-top:8px}
.passos{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:0;padding:0;list-style:none}
.passos li{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.passos b.n{display:block;font-family:"Space Grotesk",var(--sans);font-size:32px;line-height:1;color:var(--acc);margin-bottom:6px}
code{font-family:Consolas,"Cascadia Mono",monospace;font-size:.95em;background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:0 4px}
.paginas{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
.paginas a{display:block;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.paginas img{display:block;width:100%;height:auto}
.paginas a:hover{outline:3px solid var(--acc)}
.duas{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px 40px;align-items:start}
ul.lista{margin:0;padding-left:22px}
ul.lista li{margin-bottom:8px}
.ep{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,5fr);gap:20px 36px;align-items:start;padding:22px 0;border-top:1px solid var(--line)}
.ep:first-of-type{border-top:0;padding-top:4px}
.ep .capa{display:block;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.ep .capa img{display:block;width:100%;height:auto}
.ep .rot{font-size:16px;font-weight:700;color:var(--acc);margin-bottom:2px}
.ep h3{margin-bottom:10px}
.abrir{display:inline-flex;align-items:center;min-height:46px;padding:8px 16px;border-radius:8px;background:var(--acc);color:var(--bg);font-weight:700;text-decoration:none}
.abrir:hover{filter:brightness(1.1)}
footer{font-size:16px}
@media(max-width:1000px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.paginas{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:760px){.passos,.duas{grid-template-columns:minmax(0,1fr)}.ep{grid-template-columns:minmax(0,1fr)}.ep .capa{max-width:320px}}
@media(max-width:600px){body{font-size:16px}.sub{font-size:17px}.cards{grid-template-columns:minmax(0,1fr)}.paginas{grid-template-columns:repeat(2,minmax(0,1fr))}}
"""

FONTES_HTML = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
               '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700'
               '&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">\n')


def pagina(titulo, meta, volta_href, volta_txt, corpo):
    return ('<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{e(titulo)}</title>\n{meta}{FONTES_HTML}<style>{CSS}</style>\n</head>\n<body>\n'
            f'<a class="volta" href="{volta_href}">{volta_txt}</a>\n{corpo}\n</body>\n</html>\n')


def episodio_01(repo):
    """Lei de Benford no Cartão de Pagamento do Governo Federal."""
    pasta = SERIE / "01-benford"
    C = json.loads((pasta / "cpgf_resultados.json").read_text(encoding="utf-8"))
    total = sum(t["valor"] for t in C["tipos"])
    tipos = {t["tipo"]: t for t in C["tipos"]}
    sig = 100 * tipos["Informações protegidas por sigilo"]["valor"] / total
    comp, saq, c26, lim = C["compras"], C["saques"], C["compras_2026"], C["perto_do_limite"]
    frac = C["mesmo_dia_mesmo_fornecedor_passa_limite"]
    limite = br(C["limite_2026"], 2)
    planilha = pasta / "cpgf_benford_2026.xlsx"
    mb = planilha.stat().st_size / 1024 ** 2
    codigo = f"{repo}/tree/main/linkedin/serie/01-benford"
    arq = lambda n: f'<a href="{repo}/blob/main/linkedin/serie/01-benford/{n}"><code>{n}</code></a>'
    paginas = sorted((pasta / "png").glob("pagina-*.png"))

    corpo = f"""<header class="band strip">
  <div class="wrap">
    <div class="olho">SÉRIE {NOME.upper()} · EPISÓDIO 1</div>
    <h1>Lei de Benford no cartão do governo federal</h1>
    <p class="sub">Testei a lei em {br(C['linhas'], 0)} transações do Cartão de Pagamento do Governo Federal, de jan/2025 a out/2026, baixadas do Portal da Transparência. A lei passou nas compras, reprovou nos saques e mostrou onde o limite de compra aperta. Ela não prova irregularidade: diz onde olhar primeiro.</p>
    <div class="acoes">
      <a class="bt cheio" href="cpgf_benford_2026.xlsx" download>Baixar a planilha<small>Excel, só fórmulas, {br(mb, 1)} MB</small></a>
      <a class="bt vazado" href="carrossel.pdf" download>Baixar o carrossel<small>PDF, 10 páginas</small></a>
      <a class="bt vazado" href="{codigo}">Ver o código<small>Python, no GitHub</small></a>
    </div>
  </div>
</header>
<main class="tn-aba">
  <section class="band sec tn-sec" id="resultados">
    <div class="wrap">
      <h2>O que apareceu</h2>
      <div class="cards">
        <div class="card alerta"><div class="rot">Saques: reprovou</div><div class="num">{br(saq['mad1'], 3)}</div><p>de desvio médio, fora da lei. E estava certa: {br(C['pct_redondo']['saque'], 1)}% dos saques são valores redondos, porque o caixa eletrônico só entrega nota inteira.</p></div>
        <div class="card ok"><div class="rot">Compras: passou</div><div class="num">{br(comp['mad1'], 4)}</div><p>de desvio médio em {br(comp['n'], 0)} compras: conformidade aceitável no critério de Nigrini.</p></div>
        <div class="card alerta"><div class="rot">Limite de R$ {limite}</div><div class="num">{lim['200_abaixo']} × {lim['200_acima']}</div><p>compras de 2026 nos R$ 200 logo abaixo do limite, contra as dos R$ 200 logo acima. Em {frac['casos']} casos, a mesma pessoa comprou do mesmo fornecedor no mesmo dia e passou do limite somando as notas.</p></div>
        <div class="card"><div class="rot">Sob sigilo</div><div class="num">{br(sig, 0)}%</div><p>do valor aparece só como "informações protegidas por sigilo". Nenhum teste enxerga o que não está publicado.</p></div>
      </div>
      <p class="legenda"><span><i style="background:var(--ok)"></i>Segue a lei</span><span><i style="background:var(--alerta)"></i>Pede um olhar</span><span><i style="background:var(--acc)"></i>Limite do teste</span><span>Desvio médio (MAD): até 0,006 próxima, até 0,012 aceitável, até 0,015 marginal, acima disso fora da lei</span></p>
      <p class="fonte">Fonte: Portal da Transparência, CPGF, extratos de jan/2025 a out/2026. Cálculo meu, conferido no Excel. Critério de Nigrini (2012). Limite de pequeno vulto de 2026: Portaria MF 1.344/2023 (tabela da UFMG).</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="confira">
    <div class="wrap">
      <h2>Confira você mesmo, sem programar</h2>
      <ol class="passos">
        <li><b class="n">1</b><b>Aba Dados.</b> As {br(lim['compras_2026'], 0)} compras de 2026, uma por linha. As colunas E e F tiram o primeiro e os dois primeiros dígitos com fórmula.</li>
        <li><b class="n">2</b><b>Aba Benford.</b> Conta quantas compras começam com cada dígito e compara com <code>LOG10(1+1/d)</code>. O desvio médio em <code>B13</code> dá {br(c26['mad1'], 4)}, igual ao do código.</li>
        <li><b class="n">3</b><b>Aba Limite.</b> Compras por faixa de R$ 100 perto do limite. <code>G3</code> e <code>G4</code> dão {lim['200_abaixo']} e {lim['200_acima']}, iguais ao do código.</li>
      </ol>
      <p class="legenda"><span>Planilha de 2026: o limite de 2025 não foi conferido na fonte oficial</span><span>Compras abaixo de R$ 10 ficam fora do teste de dígitos</span></p>
      <p class="fonte">Fonte: <code>cpgf_benford_2026.xlsx</code>, gerada por {arq('cpgf_planilha.py')} e recalculada no Excel. Sem nome nem CPF de portador: só data, órgão, tipo e valor.</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="carrossel">
    <div class="wrap">
      <h2>O carrossel publicado no LinkedIn</h2>
      <div class="paginas">{''.join(f'<a href="img/{p.name}" aria-label="Abrir a página {i} do carrossel em tamanho cheio"><img src="img/{p.name}" alt="Página {i} de {len(paginas)} do carrossel" loading="lazy" width="1080" height="1350"></a>' for i, p in enumerate(paginas, 1))}</div>
      <p class="legenda"><span>Toque numa página para abrir em tamanho cheio</span><span>Ordem: da esquerda para a direita, de cima para baixo</span></p>
      <p class="fonte">Fonte: {arq('build_carrossel.py')}, que lê os números de <code>cpgf_resultados.json</code>.</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="metodo">
    <div class="wrap duas">
      <div>
        <h2>Dados e método</h2>
        <ul class="lista">
          <li>Download mensal do Portal da Transparência, de jan/2025 a out/2026: {br(C['linhas'], 0)} linhas, {C['orgaos']} órgãos e {br(C['unidades'], 0)} unidades gestoras.</li>
          <li>Teste do primeiro dígito e dos dois primeiros dígitos, separado por tipo de transação: compras e saques não se misturam.</li>
          <li>Valores abaixo de R$ 10 ficam fora, como recomenda Nigrini. As compras cobrem {br(comp['ordens'], 0)} ordens de grandeza, o que a lei pede.</li>
          <li>Limite: compras de 2026 contra o limite de pequeno vulto de R$ {limite} por compra.</li>
        </ul>
      </div>
      <div>
        <h2>Sigilo</h2>
        <ul class="lista">
          <li>Nenhum nome ou CPF de portador, nem nome de fornecedor, aparece no site, na planilha ou no carrossel.</li>
          <li>Os arquivos originais do portal ficam só no meu computador. O código lê esses arquivos e grava apenas totais.</li>
          <li>Código: {arq('cpgf_analise.py')} (análise) e {arq('cpgf_planilha.py')} (planilha).</li>
        </ul>
      </div>
    </div>
    <div class="wrap"><p class="fonte">Fonte: <a href="https://portaldatransparencia.gov.br/download-de-dados/cpgf">portaldatransparencia.gov.br/download-de-dados/cpgf</a>.</p></div>
  </section>

  <section class="band sec tn-sec" id="fontes">
    <div class="wrap">
      <h2>O que li antes de testar</h2>
      <ul class="lista">
        <li>Newcomb (1881), <i>Note on the frequency of use of the different digits in natural numbers</i>: as tábuas de logaritmo gastas nas primeiras páginas.</li>
        <li>Benford (1938), <i>The law of anomalous numbers</i>: o padrão conferido em mais de 20 mil números.</li>
        <li>Hill (1995), <i>A statistical derivation of the significant-digit law</i>: por que misturas de muitas fontes seguem a lei.</li>
        <li>Nigrini (1999), <i>I've got your number</i>, e Nigrini (2012), <i>Benford's Law</i>: o uso em auditoria e o critério do desvio médio.</li>
        <li>Bugarin e Cunha (2017), TCU: a lei aplicada a 2.081 itens de uma obra pública.</li>
        <li>Deckert, Myagkov e Ordeshook (2011): em eleições simuladas, a lei acusou fraude em 34% das limpas e deixou passar 60% das fraudadas.</li>
      </ul>
      <p class="fonte">Fonte: os textos citados acima; números de cada estudo conferidos no original.</p>
    </div>
  </section>
</main>
<footer class="band"><div class="wrap"><b>Bruno Joaquim</b> · Série {NOME}, episódio 1. Dados públicos do Portal da Transparência; cálculo meu. <a href="{codigo}">Código no GitHub</a>.</div></footer>"""

    copiar = {"cpgf_benford_2026.xlsx": planilha, "carrossel.pdf": pasta / "carrossel.pdf"}
    return {"n": "01", "pasta": "01-benford", "titulo": "Lei de Benford no cartão do governo federal",
            "resumo": f"{br(C['linhas'], 0)} transações públicas testadas com uma lei de 1881. A lei passou nas compras, reprovou nos saques e mostrou {lim['200_abaixo']} compras logo abaixo do limite, contra {lim['200_acima']} logo acima.",
            "quando": "dez/2026", "corpo": corpo, "copiar": copiar, "paginas": paginas}


def episodio_02(repo):
    """Prejuízo e o prazo de entrega do balanço (DFP na CVM)."""
    pasta = SERIE / "02-balanco-atrasado"
    R = json.loads((pasta / "resultados.json").read_text(encoding="utf-8"))
    N, Rs, S = R["noticia"], R["resultado"], R["sem_2019_2020"]
    pc = lambda x: br(100 * x, 1) + "%"
    d_ma = N["nao"]["dias_vs_esperada_media_w"] - N["sim"]["dias_vs_esperada_media_w"]
    d_sem = S["noticia"]["nao"]["dias_vs_esperada_media_w"] - S["noticia"]["sim"]["dias_vs_esperada_media_w"]
    vezes = Rs["sim"]["apos_prazo"] / Rs["nao"]["apos_prazo"]
    reap = list(R["avisos"].values())[0]
    planilha = pasta / "balanco_atrasado_2016_2025.xlsx"
    mb = planilha.stat().st_size / 1024 ** 2
    codigo = f"{repo}/tree/main/linkedin/serie/02-balanco-atrasado"
    arq = lambda n: f'<a href="{repo}/blob/main/linkedin/serie/02-balanco-atrasado/{n}"><code>{n}</code></a>'
    paginas = sorted((pasta / "png").glob("pagina-*.png"))
    obs, cias = br(R["observacoes"], 0), R["companhias"]

    corpo = f"""<header class="band strip">
  <div class="wrap">
    <div class="olho">SÉRIE {NOME.upper()} · EPISÓDIO 2</div>
    <h1>Prejuízo e o prazo do balanço</h1>
    <p class="sub">Refiz um estudo da RAE (2020) com o dado aberto da CVM: {obs} balanços anuais de {cias} companhias abertas, de 2016 a 2025, sem o setor financeiro. Quem teve prejuízo entregou depois do prazo legal {br(vezes, 1)} vezes mais, em todos os 10 anos.</p>
    <div class="acoes">
      <a class="bt cheio" href="{planilha.name}" download>Baixar a planilha<small>Excel, só fórmulas, {br(mb, 1)} MB</small></a>
      <a class="bt vazado" href="carrossel.pdf" download>Baixar o carrossel<small>PDF, 10 páginas</small></a>
      <a class="bt vazado" href="{codigo}">Ver o código<small>Python, no GitHub</small></a>
    </div>
  </div>
</header>
<main class="tn-aba">
  <section class="band sec tn-sec" id="resultados">
    <div class="wrap">
      <h2>O que apareceu</h2>
      <div class="cards">
        <div class="card alerta"><div class="rot">Depois do prazo legal</div><div class="num">{pc(Rs['sim']['apos_prazo'])}</div><p>dos balanços com prejuízo, contra {pc(Rs['nao']['apos_prazo'])} dos sem prejuízo. Em {R['anos_prejuizo_atrasa_mais']} de 10 anos, o prejuízo atrasou mais.</p></div>
        <div class="card alerta"><div class="rot">Dias até entregar (mediana)</div><div class="num">{Rs['sim']['dias_ate_entrega_mediana']:.0f} × {Rs['nao']['dias_ate_entrega_mediana']:.0f}</div><p>do fim do ano até a entrega: com prejuízo contra sem prejuízo. O prazo é o mesmo para todos.</p></div>
        <div class="card"><div class="rot">Má notícia contra a data esperada</div><div class="num">+{br(d_ma, 1)} dias</div><p>para quem teve lucro menor que no ano anterior. O estudo achou 4 a 5 dias nos balanços anuais de 2010 a 2016.</p></div>
        <div class="card ok"><div class="rot">Sem os anos da pandemia</div><div class="num">+{br(d_sem, 1)} dias</div><p>tirando 2019 e 2020 (prazo de 2019 prorrogado pela CVM). O sinal fica; o tamanho diminui.</p></div>
      </div>
      <p class="legenda"><span><i style="background:var(--alerta)"></i>Prejuízo atrasa</span><span><i style="background:var(--acc)"></i>Replicação do estudo</span><span><i style="background:var(--ok)"></i>Teste sem a pandemia</span><span>Data esperada: mesmo dia da semana da entrega do ano anterior</span></p>
      <p class="fonte">Fonte: CVM, dados abertos, DFP de companhias abertas (versão 1 = entrega original) e cadastro. Cálculo meu, conferido no Excel. Prazo: Resolução CVM 80, art. 30, II, a; 2019: Deliberação CVM 849/2020.</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="confira">
    <div class="wrap">
      <h2>Confira você mesmo, sem programar</h2>
      <ol class="passos">
        <li><b class="n">1</b><b>Aba Dados.</b> Os {obs} balanços, um por linha: código CVM, datas de entrega e lucro. As colunas G a O calculam prazo, data esperada, atraso e as marcas de boa notícia e prejuízo.</li>
        <li><b class="n">2</b><b>Aba Resumo.</b> <code>E9</code> e <code>E10</code> dão {pc(Rs['sim']['apos_prazo'])} e {pc(Rs['nao']['apos_prazo'])} depois do prazo; <code>D12</code> dá {br(d_ma, 2)} dias entre má e boa notícia. Iguais ao do código.</li>
        <li><b class="n">3</b><b>Aba Por ano.</b> Os mesmos números ano a ano. <code>C13</code> conta os anos em que o prejuízo atrasou mais: {R['anos_prejuizo_atrasa_mais']}.</li>
      </ol>
      <p class="legenda"><span>Dias contra a data esperada aparados em 1% e 99%, como no estudo</span><span>62 números do Excel conferidos com o código</span></p>
      <p class="fonte">Fonte: <code>{planilha.name}</code>, gerada por {arq('planilha.py')} e recalculada no Excel. Sem nome de companhia: só o código CVM.</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="carrossel">
    <div class="wrap">
      <h2>O carrossel publicado no LinkedIn</h2>
      <div class="paginas">{''.join(f'<a href="img/{p.name}" aria-label="Abrir a página {i} do carrossel em tamanho cheio"><img src="img/{p.name}" alt="Página {i} de {len(paginas)} do carrossel" loading="lazy" width="1080" height="1350"></a>' for i, p in enumerate(paginas, 1))}</div>
      <p class="legenda"><span>Toque numa página para abrir em tamanho cheio</span><span>Ordem: da esquerda para a direita, de cima para baixo</span></p>
      <p class="fonte">Fonte: {arq('build_carrossel.py')}, que lê os números de <code>resultados.json</code>.</p>
    </div>
  </section>

  <section class="band sec tn-sec" id="metodo">
    <div class="wrap duas">
      <div>
        <h2>Dados e método</h2>
        <ul class="lista">
          <li>Dados abertos da CVM: DFP de 2015 a 2025 (2015 só como ano anterior) e cadastro das companhias.</li>
          <li>Entrega = data de recebimento da versão 1 da DFP. Lucro = conta 3.11 da DRE, consolidada quando existe.</li>
          <li>Boa notícia = lucro maior que o do ano anterior, como no estudo. Prejuízo = lucro do ano abaixo de zero.</li>
          <li>Fora: {br(R['fora']['setor financeiro'], 0)} balanços do setor financeiro, {R['fora']['sem entrega no ano anterior']} sem entrega no ano anterior e {R['fora']['sem lucro líquido (3.11) do ano e do comparativo']} sem lucro do ano e do comparativo.</li>
        </ul>
      </div>
      <div>
        <h2>Limites</h2>
        <ul class="lista">
          <li>Comparação simples: o estudo usou regressão com tamanho, rentabilidade, endividamento e governança.</li>
          <li>A CVM só guarda a DRE da última versão: em {br(reap, 0)} balanços, o lucro vem da reapresentação. A data de entrega é sempre a original.</li>
          <li>Não mostra a causa nem acusa ninguém: entregar perto do prazo é legal.</li>
          <li>Código: {arq('analise.py')} (análise) e {arq('planilha.py')} (planilha).</li>
        </ul>
      </div>
    </div>
    <div class="wrap"><p class="fonte">Fonte: <a href="https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp">dados.cvm.gov.br/dataset/cia_aberta-doc-dfp</a>.</p></div>
  </section>

  <section class="band sec tn-sec" id="fontes">
    <div class="wrap">
      <h2>O que li antes de testar</h2>
      <ul class="lista">
        <li>Vivas, Ferreira e Costa (2020), <i>Más (boas) notícias e postergação (antecipação) de divulgação de demonstrações financeiras</i>, RAE 60(5), DOI 10.1590/S0034-759020200505: 5.356 divulgações de 2010 a 2016.</li>
        <li>Givoly e Palmon (1982), The Accounting Review 57(3): o atraso das más notícias nos EUA.</li>
        <li>Bagnoli, Kross e Watts (2002), Journal of Accounting Research 40(5): a data esperada pelo mesmo dia da semana do ano anterior.</li>
        <li>Resolução CVM 80/2022, art. 30, II, a: prazo de 3 meses para a DFP. Deliberação CVM 849/2020, itens I e III: 2 meses a mais para o balanço de 2019.</li>
      </ul>
      <p class="fonte">Fonte: os textos citados acima; números do estudo conferidos no original.</p>
    </div>
  </section>
</main>
<footer class="band"><div class="wrap"><b>Bruno Joaquim</b> · Série {NOME}, episódio 2. Dados públicos da CVM; cálculo meu. <a href="{codigo}">Código no GitHub</a>.</div></footer>"""

    copiar = {planilha.name: planilha, "carrossel.pdf": pasta / "carrossel.pdf"}
    return {"n": "02", "pasta": "02-balanco-atrasado", "titulo": "Prejuízo e o prazo do balanço",
            "resumo": f"{obs} balanços anuais da CVM, de 2016 a 2025. Quem teve prejuízo entregou depois do prazo legal {br(vezes, 1)} vezes mais, em todos os 10 anos; um estudo da RAE de 2020 se repetiu.",
            "quando": "dez/2026", "corpo": corpo, "copiar": copiar, "paginas": paginas}


EPISODIOS = [episodio_01, episodio_02]


def montar(dist, og, repo):
    """Grava docs/serie/. og(titulo, descricao, imagem, tamanho, caminho) vem do build.py."""
    raiz = dist / "serie"
    eps = [f(repo) for f in EPISODIOS]
    for ep in eps:
        destino = raiz / ep["pasta"]
        (destino / "img").mkdir(parents=True)
        for nome, origem in ep["copiar"].items():
            shutil.copy(origem, destino / nome)
        for p in ep["paginas"]:
            shutil.copy(p, destino / "img" / p.name)
        # capa para a prévia do link (1.200 x 628): o título da página 1 do carrossel
        Image.open(ep["paginas"][0]).convert("RGB").crop((0, 170, 1080, 735)).resize((1200, 628)).save(
            destino / "img" / "capa.jpg", quality=85, optimize=True)
        meta = og(f"{ep['titulo']} · {NOME}", ep["resumo"], f"serie/{ep['pasta']}/img/capa.jpg", (1200, 628),
                  f"serie/{ep['pasta']}/")
        (destino / "index.html").write_text(
            pagina(f"{ep['titulo']} · {NOME} · Bruno Joaquim", meta, "../index.html", f"← Série {NOME}: todos os episódios",
                   ep["corpo"]), encoding="utf-8")

    lista = "".join(f"""<article class="ep"><a class="capa" href="{ep['pasta']}/index.html" aria-label="Abrir o episódio {int(ep['n'])}"><img src="{ep['pasta']}/img/pagina-01.png" alt="Capa do carrossel do episódio {int(ep['n'])}" width="1080" height="1350" loading="lazy"></a>
      <div><div class="rot">Episódio {int(ep['n'])} · {ep['quando']}</div><h3>{e(ep['titulo'])}</h3><p>{e(ep['resumo'])}</p>
      <a class="abrir" href="{ep['pasta']}/index.html">Abrir o episódio {int(ep['n'])} →</a></div></article>""" for ep in reversed(eps))
    corpo = f"""<header class="band strip">
  <div class="wrap">
    <div class="olho">SÉRIE DE ESTUDOS</div>
    <h1>{NOME}</h1>
    <p class="sub">Um estudo acadêmico por semana, lido no original e testado em dados públicos. Cada episódio traz a planilha para você conferir a conta sem programar, o código e as fontes.</p>
  </div>
</header>
<main class="tn-aba">
  <section class="band sec tn-sec" id="episodios">
    <div class="wrap">
      <h2>Episódios</h2>
      {lista}
      <p class="legenda"><span>Mais recente primeiro</span><span>Imagem: capa do carrossel publicado no LinkedIn</span></p>
      <p class="fonte">Fonte: dados públicos citados em cada episódio. Nenhum dado de empresa onde trabalho.</p>
    </div>
  </section>
</main>
<footer class="band"><div class="wrap"><b>Bruno Joaquim</b> · finanças, controladoria e BI. <a href="../index.html">Portfólio de BI</a> · <a href="{repo}">Código no GitHub</a>.</div></footer>"""
    ultimo = eps[-1]
    meta = og(f"Série {NOME} · Bruno Joaquim", "Um estudo acadêmico por semana, testado em dados públicos, com planilha para conferir.",
              f"serie/{ultimo['pasta']}/img/capa.jpg", (1200, 628), "serie/")
    (raiz / "index.html").write_text(pagina(f"Série {NOME} · Bruno Joaquim", meta, "../index.html", "← Portfólio de BI", corpo),
                                     encoding="utf-8")
    return eps
