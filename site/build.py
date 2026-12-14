#!/usr/bin/env python3
"""
Monta o site do portfólio em docs/ (a pasta que o GitHub Pages publica):

    python -I build.py

- docs/index.html: página inicial (index.src.html com os dados dos casos e o
  gabarito dos eventos plantados);
- docs/casos/NN-.../index.html: cada caso, com doctype e um link de volta;
- docs/img/: miniaturas (gerar antes com `node capturar_miniaturas.js`);
- site/artifact/index.html (fora do git): a mesma página com as miniaturas
  embutidas e os casos apontando para os artifacts publicados de cada um.

Antes de gravar, confere que cada evento do gabarito é achado por pelo menos
um caso e que todo caso, miniatura e evento citado existe.
"""

import base64
import io
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I não põe a pasta do script no caminho
import serie  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
DIST = RAIZ / "docs"
ARTIFACT = AQUI / "artifact" / "index.html"
REPO = "https://github.com/Bruno03j/portfolio"
SITE = "https://bruno03j.github.io/portfolio/"
# contatos mostrados na página (None = não aparece)
CURRICULO = "curriculo-bruno-joaquim.pdf"  # versão pública: sem telefone, e-mail, nome do empregador atual nem valores
CONTATO = {"linkedin": "https://www.linkedin.com/in/bruno03joaquim/", "email": None, "curriculo": CURRICULO}

# linha do tempo da página inicial; o empregador atual fica anônimo (decisão de 08/12/2026)
EXPERIENCIA = [
    {"per": "07/2025 – atual", "tit": "Rede de lojas de moda (MT) · Analista administrativo",
     "txt": "DRE das lojas próprias e das franquias, conferência dos lançamentos contra o plano de contas, metas por vendedor e por dia, comissão e folha, painéis para a diretoria e rotinas automáticas que buscam os dados do ERP por API."},
    {"per": "03/2024 – 07/2025", "tit": "Ademicon, Disbrava Ford e Moto G",
     "txt": "Relatórios financeiros e acompanhamento de margens, compras e controle de estoque, vendas e financiamento."},
    {"per": "09/2022 – 11/2023", "tit": "Agro Amazônia · Analista de marketing (geração de demanda)",
     "txt": "Metas e produtividade dos vendedores do projeto e apresentação dos resultados aos fornecedores parceiros."},
    {"per": "04/2016 – 09/2022", "tit": "Agro Amazônia · De menor aprendiz a analista de controladoria",
     "txt": "Conciliação e análise de balancetes, lançamentos fiscais, fechamentos contábeis, relatórios financeiros para a diretoria e apoio a auditorias interna e externa."},
]


def og(titulo, descricao, imagem, tamanho, caminho):
    """Tags Open Graph: a prévia com imagem quando o link é colado no LinkedIn."""
    def e(s):
        return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    return ('<meta name="description" content="%s">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:locale" content="pt_BR">\n'
            '<meta property="og:site_name" content="Bruno Joaquim · finanças, controladoria e BI">\n'
            '<meta property="og:title" content="%s">\n'
            '<meta property="og:description" content="%s">\n'
            '<meta property="og:image" content="%s">\n'
            '<meta property="og:image:width" content="%d">\n'
            '<meta property="og:image:height" content="%d">\n'
            '<meta property="og:image:alt" content="%s">\n'
            '<meta property="og:url" content="%s">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            % (e(descricao), e(titulo), e(descricao), SITE + imagem, tamanho[0], tamanho[1], e(titulo), SITE + caminho)
            + ICONE + '\n')


# ícone da aba: "BJ" nas cores do site, dentro da própria página (sem arquivo e sem 404)
ICONE = ('<link rel="icon" href="data:image/svg+xml,'
         "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
         "%3Crect width='64' height='64' rx='14' fill='%230b1a66'/%3E"
         "%3Ctext x='32' y='43' font-family='Arial,sans-serif' font-size='30' font-weight='700' "
         "fill='%23fff' text-anchor='middle'%3EBJ%3C/text%3E%3C/svg%3E\">")


def vitrine(origem):
    """Print do Power BI (1920x1080) reduzido a 1280x720 para a página inicial."""
    from PIL import Image
    im = Image.open(origem).convert("RGB")
    assert im.size == (1920, 1080), (origem, im.size)
    buf = io.BytesIO()
    im.resize((1280, 720), Image.LANCZOS).save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    return buf.getvalue()


def documento(meta, html, antes_do_corpo=""):
    """Página completa com <head> e <body> explícitos (leitores de prévia de link exigem o <head>).
    Tudo antes do cabeçalho da página (title, meta, fontes, style) vai para o <head>."""
    # a página inicial abre com o menu fixo; os casos, com a faixa
    i = min(html.index(m) for m in ('<div class="menu', '<header class="band strip">') if m in html)
    # charset e viewport já vão no topo; as cópias da página (e a meta só do claude.ai) saem
    cabeca = re.sub(r'<meta (charset="utf-8"|name="viewport"[^>]*|name="claude:[^>]*)>\n?', "", html[:i]).strip()
    return ('<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + meta + cabeca + '\n</head>\n<body>\n' + antes_do_corpo + html[i:].rstrip() + '\n</body>\n</html>\n')

CASOS = [
    {"n": "01", "pasta": "01-dre", "titulo": "DRE comparativo", "area": "fin",
     "problema": "A diretoria comparava a DRE de um ano com o outro somando todas as lojas: a loja nova inflava o crescimento e erro de lançamento só aparecia no fechamento.",
     "construi": "Comparativo 2026 x 2025 na horizontal (R$ e %) e na vertical (peso no faturamento), só com lojas comparáveis mês a mês, e regras que apontam documento repetido e custo fora do padrão até o lançamento.",
     "conferencia": "A receita da DRE bate com as vendas em cada loja e mês, ao centavo; os testes do gerador fecham devoluções, custo e folha.",
     "resumo": "DRE 2026 x 2025 só com lojas comparáveis, com alerta de lançamento repetido ou fora do padrão.",
     "conf_curta": "A receita da DRE bate com as vendas em cada loja e mês, ao centavo.",
     "ferramentas": ["Python", "JavaScript", "HTML e CSS"]},
    {"n": "02", "pasta": "02-vendas-metas", "titulo": "Vendas e metas", "area": "com",
     "problema": "A meta era cobrada no fim do mês, por loja, numa planilha. Não se via quem puxava ou segurava a loja, nem desconto fora da política.",
     "construi": "Painel comercial com venda, meta, equipe e calendário diário; ranking por ticket, peças por atendimento e desconto; alertas de desconto fora da política, loja sem gerente e meta muito abaixo.",
     "conferencia": "A venda de cada vendedor soma a venda da loja, e a meta da loja é a soma das metas da equipe.",
     "resumo": "Meta por vendedor e por dia, ranking da equipe e alerta de desconto fora da política.",
     "conf_curta": "A venda dos vendedores soma a da loja, e a meta da loja soma a da equipe.",
     "ferramentas": ["Python", "JavaScript", "HTML e CSS"]},
    {"n": "03", "pasta": "03-estoque", "titulo": "Estoque e transferências", "area": "est",
     "problema": "O estoque só aparecia como número de fim de mês por loja: não se via a peça mais procurada acabando na rede, nem quanto de cada compra ia para o outlet.",
     "construi": "Saldo de cada loja e produto dia a dia, reconstruído dos movimentos: cobertura, sell-through, dias de ruptura, venda perdida e sugestão de transferência de onde sobra para onde falta.",
     "conferencia": "O saldo reconstruído bate com o fechamento mensal em 32.832 combinações de loja, produto e mês.",
     "resumo": "Saldo diário por loja e produto, ruptura, venda perdida e sugestão de transferência.",
     "conf_curta": "O saldo reconstruído bate com o fechamento em 32.832 combinações.",
     "ferramentas": ["Python", "JavaScript", "HTML e CSS"]},
    {"n": "04", "pasta": "04-compras", "titulo": "Plano de compras por categoria e grade", "area": "est",
     "problema": "A compra da coleção seguinte repetia o volume da anterior, com a mesma grade para todas as categorias. Venda que não aconteceu por falta de estoque não deixava registro.",
     "construi": "Plano de compras (OTB) que parte da demanda real: venda mais venda perdida por ruptura, sobra do outlet para calibrar, e a curva de tamanhos de cada categoria no lugar da grade única.",
     "conferencia": "A ruptura em SQL bate com a do caso 03 em 494 pares, e o plano calculado na página bate com a consulta SQL ao centavo.",
     "resumo": "Plano de compras (OTB) pela demanda real, com a curva de tamanhos de cada categoria.",
     "conf_curta": "O plano da página bate com a consulta SQL ao centavo.",
     "ferramentas": ["SQL", "Python", "JavaScript", "HTML e CSS"]},
    {"n": "05", "pasta": "05-release", "titulo": "Release de resultados", "area": "fin",
     "problema": "Toda empresa listada publica um release a cada trimestre, num formato que o mercado conhece. Montar esse documento costuma levar dias de planilha.",
     "construi": "O release trimestral gerado da base, no formato de Inditex, H&M, Gap, Uniqlo, Renner e C&A: manchete e mensagem escritas a partir dos números, ponte de margem e EBITDA ajustado.",
     "conferencia": "A receita bate com a DRE em 234 combinações de loja e mês, e a manchete da página bate com a consulta SQL em todos os trimestres.",
     "resumo": "Release trimestral no formato das varejistas listadas, com ponte de margem e EBITDA ajustado.",
     "conf_curta": "A manchete bate com a consulta SQL em todos os trimestres.",
     "ferramentas": ["SQL", "Python", "JavaScript", "HTML e CSS"]},
    {"n": "06", "pasta": "06-powerbi", "titulo": "DRE em Power BI", "area": "fin", "vitrine": "prints/dre.jpg",
     "problema": "Vaga de analista financeiro e de controladoria pede Power BI pelo nome. Faltava o mesmo trabalho da DRE na ferramenta do dia a dia.",
     "construi": "Projeto Power BI em formato PBIP: Power Query lendo os CSVs, modelo estrela, 31 medidas DAX de cálculo (DRE, ano anterior, EBITDA ajustado, vendas mesmas lojas) e relatório em 3 páginas.",
     "conferencia": "O relatório aberto no Power BI Desktop mostra os números calculados em SQL, que batem com o release do caso 05.",
     "resumo": "A DRE em Power BI: Power Query, modelo estrela e 31 medidas DAX, em projeto PBIP.",
     "conf_curta": "O Power BI mostra os mesmos números da consulta SQL e do release do caso 05.",
     "ferramentas": ["Power BI", "DAX", "Power Query", "SQL", "Python"]},
    {"n": "07", "pasta": "07-orcamento-pessoal", "titulo": "Orçamento de pessoal", "area": "fin", "vitrine": "prints/orcamento.jpg",
     "problema": "Vaga de orçamento de P&O pede previsto, comprometido, realizado e projetado, com quadro de pessoal. Aqui com dado público e real: o orçamento de pessoal da UFMT, da UFMS e da UFG de 2020 a 2026.",
     "construi": "Execução mês a mês, projeção do fim do ano testada nos anos que já fecharam, quadro e aposentadorias, custo por servidor nas 66 federais e, na Arvoredo, o mesmo orçamento numa empresa com CLT: turnover, encargos e orçado x realizado.",
     "conferencia": "A projeção e o custo das 66 universidades foram refeitos só com fórmulas no Excel e batem ao centavo; a DRE da Arvoredo bate com a folha em cada loja e mês.",
     "resumo": "Previsto, comprometido, realizado e projetado da folha da UFMT, da UFMS e da UFG, com projeção testada nos anos já fechados.",
     "conf_curta": "Projeção e custo das 66 federais refeitos no Excel só com fórmulas: batem ao centavo.",
     "ferramentas": ["Power BI", "DAX", "Power Query", "Excel", "Python"]},
]

# como cada caso mostra cada evento (o texto usa os dados do gabarito)
PARES = {
    ("01", "E1"): "A rede entra só com lojas comparáveis mês a mês: a {E1.loja} fica fora até ter o mesmo mês do ano anterior.",
    ("01", "E2"): "O custo da reforma da {E2.loja} em mar/26 aparece como lançamento fora do padrão na DRE.",
    ("01", "E3"): "O mapa loja × mês mostra a {E3.loja} abaixo da rede de jun a ago/26; o tour cruza com a saída da gerente.",
    ("01", "E5"): "A regra de documento repetido acha o {E5.documento} lançado duas vezes na ocupação da {E5.loja}.",
    ("02", "E2"): "O calendário diário mostra a {E2.loja} sem venda por {E2.dias_fechada} dias em mar/26.",
    ("02", "E3"): "O alerta de loja sem gerente aparece na {E3.loja} entre a saída da gerente e a chegada da substituta.",
    ("02", "E4"): "O ranking e o alerta de desconto apontam o vendedor {E4.vendedor} da {E4.loja}, acima dos 10% da política.",
    ("03", "E6"): "O {E6.sku} fica sem estoque na maior parte da rede, com venda perdida estimada.",
    ("03", "E7"): "O {E7.sku} tem o pior sell-through e manda {E7.pecas_para_outlet} peças para o outlet.",
    ("04", "E6"): "A venda perdida por ruptura entra na demanda, e o plano compra mais do que repetir a coleção.",
    ("04", "E7"): "A sobra que foi para o outlet calibra quanto comprar a mais em cada categoria.",
    ("04", "E8"): "A curva de tamanhos do {E8.categoria} pede {E8.g_mais_gg_real_pct}% de G e GG, contra {E8.g_mais_gg_padrao_pct}% da grade padrão.",
    ("05", "E1"): "As vendas mesmas lojas separam o crescimento da {E1.loja} do crescimento da rede.",
    ("05", "E2"): "A reforma da {E2.loja} sai do EBITDA ajustado do 1T26 como item não recorrente.",
    ("05", "E5"): "O aluguel em dobro da {E5.loja} sai do EBITDA ajustado do 2T26.",
    ("06", "E1"): "A medida de vendas mesmas lojas só conta a {E1.loja} um ano depois da abertura.",
    ("06", "E2"): "O Power Query marca a reforma da {E2.loja} como não recorrente, e a medida tira do EBITDA ajustado.",
    ("06", "E5"): "O Power Query numera as vezes que cada documento aparece: o {E5.documento} da {E5.loja} sai do ajustado.",
}

# eventos das contas a pagar (E9 a E12): ainda sem caso, ficam fora da página até ganharem um
SEM_CASO_AINDA = {"E9", "E10", "E11", "E12"}

# cada caso publicado como artifact próprio (usado em dist/index-artifact.html)
ARTIFACTS = {'06': '9CbZw4jiZZX547WZqZ9vwi', '01': 'QRcZLRHwrWU6hfEN7o6wdz', '02': 'Je59CUQAVeshbEyquPictF', '03': 'TLZ443YNFyX1sEdh3LvnR3', '04': 'GcLAZVwcL8khx8Ac9QYsFN', '05': 'KKhmkA8Zg9bQ8sZ9cEuq9M'}

VOLTA = ('<a href="../../index.html" style="display:block;background:#0b1a66;color:#fff;font:600 16px/1.4 Inter,system-ui,sans-serif;'
         'padding:10px max(5vw,16px);text-decoration:none">← Portfólio: todos os casos</a>\n')


def preencher(texto, eventos):
    def troca(m):
        ev, campo = m.group(1), m.group(2)
        e = eventos[ev]
        v = e["onde"].get(campo, e["numeros"].get(campo))
        assert v is not None, (ev, campo)
        if isinstance(v, float):
            v = ("%.1f" % v).replace(".", ",")
        return str(v)
    return re.sub(r"\{(E\d)\.(\w+)\}", troca, texto)


def main():
    with open(RAIZ / "dados" / "eventos_plantados.json", encoding="utf-8") as f:
        gab = json.load(f)
    eventos = {e["id"]: e for e in gab["eventos"]}
    for (n, ev) in PARES:
        assert ev in eventos and any(c["n"] == n for c in CASOS), (n, ev)
    faltando = set(eventos) - {ev for _, ev in PARES}
    # E9 a E12 só existem quando a base tem as contas a pagar; sem elas, nenhum evento pode ficar sem caso
    assert faltando <= SEM_CASO_AINDA, ("evento sem caso", faltando - SEM_CASO_AINDA)
    eventos = {k: v for k, v in eventos.items() if k not in SEM_CASO_AINDA}

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "img").mkdir(parents=True)
    vitrines = {}
    for c in CASOS:
        origem = RAIZ / "casos" / c["pasta"] / "index.html"
        mini = AQUI / "img" / ("caso-%s.jpg" % c["n"])
        assert origem.exists(), origem
        assert mini.exists(), (mini, "rode node capturar_miniaturas.js")
        html = origem.read_text(encoding="utf-8")
        if c.get("vitrine"):  # na página inicial e na prévia do link, o caso aparece pelo print do Power BI
            vitrines[c["n"]] = vitrine(RAIZ / "casos" / c["pasta"] / c["vitrine"])
            (DIST / "img" / ("pbi-%s.jpg" % c["n"])).write_bytes(vitrines[c["n"]])
        previa = ("img/pbi-%s.jpg" % c["n"], (1280, 720)) if c["n"] in vitrines else ("img/caso-%s.jpg" % c["n"], (1280, 800))
        html = documento(og("Caso %s · %s · Portfólio de Bruno Joaquim" %(c["n"], c["titulo"]), c["problema"],
                            previa[0], previa[1], "casos/%s/" % c["pasta"]), html, VOLTA)
        destino = DIST / "casos" / c["pasta"] / "index.html"
        destino.parent.mkdir(parents=True)
        destino.write_text(html, encoding="utf-8")
        shutil.copy(mini, DIST / "img" / mini.name)
        prints = RAIZ / "casos" / c["pasta"] / "prints"  # prints reais do Power BI Desktop (casos 06 e 07)
        if prints.is_dir():
            shutil.copytree(prints, destino.parent / "prints")

    eps = serie.montar(DIST, og, REPO)
    ult = max(eps, key=lambda e: int(e["n"]))
    shutil.copy(AQUI / "curriculo" / CURRICULO, DIST / CURRICULO)

    dados = {
        "serie": {"n": int(ult["n"]), "titulo": ult["titulo"], "resumo": ult["resumo"],
                  "link": "serie/%s/index.html" % ult["pasta"], "img": "serie/%s/img/capa.jpg" % ult["pasta"]},
        "experiencia": EXPERIENCIA,
        "empresa": gab["empresa"], "seed": gab["seed"], "periodo": gab["periodo"], "linhas": gab["linhas"],
        "eventos": [{"id": e["id"], "titulo": e["titulo"], "o_que": e["o_que_aconteceu"]} for e in gab["eventos"] if e["id"] in eventos],
        "casos": CASOS, "repo": REPO, "site": SITE, "contato": CONTATO,
        "vitrines": {n: "img/pbi-%s.jpg" % n for n in vitrines},
        "pares": [{"caso": n, "ev": ev, "txt": preencher(t, eventos)} for (n, ev), t in PARES.items()],
    }
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    comum = RAIZ / "casos" / "comum"
    html = ((AQUI / "index.src.html").read_text(encoding="utf-8").replace("/*DADOS*/null", texto)
            .replace("/*DICA_CSS*/", (comum / "dica.css").read_text(encoding="utf-8"))
            .replace("/*DICA_JS*/", (comum / "dica.js").read_text(encoding="utf-8")))
    capa, tam = ("img/capa.jpg", (1200, 627)) if (AQUI / "img" / "capa.jpg").exists() else ("img/caso-05.jpg", (1280, 800))
    if capa == "img/capa.jpg":
        shutil.copy(AQUI / "img" / "capa.jpg", DIST / "img" / "capa.jpg")
    (DIST / "index.html").write_text(documento(
        og("Bruno Joaquim · Portfólio de finanças, controladoria e BI",
           "DRE, orçamento e metas, com cada número conferido ao centavo. %d casos com Power BI, SQL, Python e Excel, com dados fictícios ou públicos." % len(CASOS),
           capa, tam, ""), html), encoding="utf-8")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    dados["links"] = "artifact"
    # caso ainda sem artifact próprio aponta para a página no GitHub Pages
    dados["casos"] = [dict(c, artifact=("https://claude.ai/artifact/" + ARTIFACTS[c["n"]]) if c["n"] in ARTIFACTS
                           else SITE + "casos/%s/" % c["pasta"]) for c in CASOS]
    # no artifact as miniaturas vão dentro da página
    dados["miniaturas"] = {c["n"]: "data:image/jpeg;base64," + base64.b64encode(
        (AQUI / "img" / ("caso-%s.jpg" % c["n"])).read_bytes()).decode("ascii") for c in CASOS}
    dados["vitrines"] = {n: "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii") for n, b in vitrines.items()}
    texto2 = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ARTIFACT.parent.mkdir(exist_ok=True)
    ARTIFACT.write_text(html.replace(texto, texto2, 1), encoding="utf-8")
    total = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print("docs: %d casos, %d eventos, %d pares caso x evento, %d episódios da série, %.0f KB no total"
          % (len(CASOS), len(eventos), len(PARES), len(eps), total / 1024))


if __name__ == "__main__":
    sys.exit(main())
