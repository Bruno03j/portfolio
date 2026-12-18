# Portfólio · Bruno Joaquim · finanças, controladoria e BI

**Site: [bruno03j.github.io/portfolio](https://bruno03j.github.io/portfolio/)**

DRE, orçamento e metas, com cada número conferido ao centavo. São 7 casos, cada um
com o problema, o que foi construído e a conferência que prova o número. Os dados
são fictícios (casos 01 a 06, base da Arvoredo Moda descrita abaixo) ou públicos
(caso 07). Nada vem de empresa real.

## Casos

| Caso | O que mostra | Ferramentas | Página | Código |
|---|---|---|---|---|
| 01 · DRE comparativo | DRE 2026 x 2025 só com lojas comparáveis, com alerta de lançamento repetido ou fora do padrão. | Python, JavaScript, HTML e CSS | [abrir](https://bruno03j.github.io/portfolio/casos/01-dre/) | [casos/01-dre](casos/01-dre) |
| 02 · Vendas e metas | Meta por vendedor e por dia, ranking da equipe e alerta de desconto fora da política. | Python, JavaScript, HTML e CSS | [abrir](https://bruno03j.github.io/portfolio/casos/02-vendas-metas/) | [casos/02-vendas-metas](casos/02-vendas-metas) |
| 03 · Estoque e transferências | Saldo diário por loja e produto, ruptura, venda perdida e sugestão de transferência. | Python, JavaScript, HTML e CSS | [abrir](https://bruno03j.github.io/portfolio/casos/03-estoque/) | [casos/03-estoque](casos/03-estoque) |
| 04 · Plano de compras por categoria e grade | Plano de compras (OTB) pela demanda real, com a curva de tamanhos de cada categoria. | SQL, Python, JavaScript, HTML e CSS | [abrir](https://bruno03j.github.io/portfolio/casos/04-compras/) | [casos/04-compras](casos/04-compras) |
| 05 · Release de resultados | Release trimestral no formato das varejistas listadas, com ponte de margem e EBITDA ajustado. | SQL, Python, JavaScript, HTML e CSS | [abrir](https://bruno03j.github.io/portfolio/casos/05-release/) | [casos/05-release](casos/05-release) |
| 06 · DRE em Power BI | A DRE em Power BI: Power Query, modelo estrela e 31 medidas DAX, em projeto PBIP. | Power BI, DAX, Power Query, SQL, Python | [abrir](https://bruno03j.github.io/portfolio/casos/06-powerbi/) | [casos/06-powerbi](casos/06-powerbi) |
| 07 · Orçamento de pessoal | Previsto, comprometido, realizado e projetado da folha da UFMT, da UFMS e da UFG, com projeção testada nos anos já fechados. | Power BI, DAX, Power Query, Excel, Python | [abrir](https://bruno03j.github.io/portfolio/casos/07-orcamento-pessoal/) | [casos/07-orcamento-pessoal](casos/07-orcamento-pessoal) |

## Série Do artigo à planilha

Um estudo acadêmico por semana, testado em dados públicos, com planilha para conferir.
Página da série: [bruno03j.github.io/portfolio/serie](https://bruno03j.github.io/portfolio/serie/).

| Episódio | Página | Código |
|---|---|---|
| 01 · Lei de Benford no cartão do governo federal | [abrir](https://bruno03j.github.io/portfolio/serie/01-benford/) | [linkedin/serie/01-benford](linkedin/serie/01-benford) |
| 02 · Prejuízo e o prazo do balanço | [abrir](https://bruno03j.github.io/portfolio/serie/02-balanco-atrasado/) | [linkedin/serie/02-balanco-atrasado](linkedin/serie/02-balanco-atrasado) |

---

# Base de dados de varejo (casos 01 a 06)

Base fictícia de uma rede de moda, a **Arvoredo Moda**, criada para os casos
do portfólio (painéis de vendas, metas, estoque e DRE). Nenhum dado vem de
empresa real: lojas, pessoas, produtos e valores são sorteados por um
gerador com seed fixo.

## A empresa

- 10 lojas no estado de SP: 7 em shopping e 3 de rua. Lojas de rua fecham
  domingo e feriado.
- A L10 (Piracicaba) abre em 12/07/2025. É a loja não comparável no ano
  contra ano.
- Período: 01/01/2025 a 31/12/2026, com cerca de 270 mil itens vendidos em
  160 mil cupons.
- Coleções Primavera-Verão e Outono-Inverno de 7 meses cada. O último mês é
  liquidação (30% a 50%) e coincide com o lançamento da coleção seguinte.
  Básicos ficam à venda o ano todo.
- Política de desconto: até 10%. Acima disso, só em liquidação e na Black
  Friday (20%).
- A semana vai de domingo a sábado.

## Gerar a base

Requer Python 3, só com a biblioteca padrão.

```bash
cd gerador
python gerar_base.py          # seed padrão 2026, grava em ../dados
python gerar_base.py 123      # outro seed, outra base
python -m unittest -v test_gerar_base
```

O mesmo seed reproduz a base centavo por centavo. A geração leva uns 15 s.

Os CSVs saem em formato brasileiro: separador `;`, vírgula decimal, data
`aaaa-mm-dd` e UTF-8 com BOM. Abrem direto no Excel. No Power BI, use a
localidade Português (Brasil).

## Tabelas

Modelo estrela. As dimensões começam com `dim_` e os fatos com `fato_`.

| Tabela | Grão | Liga com |
|---|---|---|
| `dim_loja` | loja | |
| `dim_vendedor` | vendedor (com admissão e desligamento) | loja |
| `dim_produto` | SKU (coleção, preço e custo) | |
| `dim_calendario` | dia (feriado, evento, semana dom–sáb) | |
| `dim_conta` | conta do plano de contas da DRE | |
| `fato_venda` | item de cupom | loja, vendedor, SKU, data |
| `fato_devolucao` | item devolvido (aponta cupom e item de origem) | loja, vendedor, SKU, data |
| `fato_meta` | vendedor x mês | loja, vendedor |
| `fato_folha` | vendedor x mês (salário e comissão) | loja, vendedor |
| `fato_entrada_estoque` | entrada do CD na loja | loja, SKU, data |
| `fato_transferencia` | envio de uma loja para outra | SKU, lojas, data |
| `fato_saida_outlet` | sobra de coleção encerrada que saiu da loja para o outlet | loja, SKU, data |
| `fato_estoque_mensal` | saldo de fim de mês por loja e SKU | loja, SKU |
| `fato_lancamento` | lançamento contábil | loja, conta, data |
| `dim_fornecedor` | fornecedor (categoria e data de cadastro) | |
| `fato_conta_pagar` | título a pagar, nota a nota (emissão, vencimento, pagamento, aprovador) | fornecedor, loja ou sede, conta, lançamento |

Detalhes que mudam o resultado:

- `fato_venda.tamanho` (P, M, G, GG; U nos acessórios) é sorteado num gerador
  separado, depois da simulação: nenhum outro valor depende dele.
- `valor_liquido` (venda) = `valor_bruto` − `valor_desconto`. A receita bruta
  da DRE é a soma de `valor_liquido`.
- Em `fato_lancamento`, o `valor` já vem com sinal: receita positiva,
  deduções, custos e despesas negativos. A DRE é a soma por grupo de conta.
- A DRE fecha exatamente com as vendas (conta 1.1), as devoluções (1.2), o
  custo (2.1) e a folha (3.1 e 3.2). Os testes garantem isso.
- O saldo de estoque fecha por loja e SKU: entradas + transferências
  recebidas − enviadas − vendas + devoluções − saída para o outlet =
  `fato_estoque_mensal` do último mês.
- No dia seguinte ao fim de cada coleção, a sobra de cada loja vai para o
  outlet. Loja nenhuma fica com estoque de coleção encerrada.
- `fato_transferencia.data_recebimento` vazio significa mercadoria em
  trânsito no fim do período.
- Comissão: vendedor 3%, sênior 3,5% sobre a própria venda líquida de
  devoluções. Gerente 1% sobre a venda da loja.
- Contas a pagar fecha com a DRE: as notas de aluguel, condomínio, energia,
  marketing e manutenção somam o lançamento de mesmo `documento_lancamento`;
  as notas da sede somam o rateio do mês (conta 6.1); as notas de mercadoria
  (centro de custo CD) somam as entradas no CD a preço de custo. Usa um gerador
  separado: as outras tabelas não mudaram com a inclusão.
- Alçada: até R$ 5 mil aprova um analista (FIN-01 ou FIN-02), até R$ 50 mil o
  gerente financeiro (GER-FIN), acima disso a diretoria (DIR).
- As notas da sede seguem a Lei de Benford no primeiro dígito (desvio médio
  aceitável pelo critério de Nigrini). As das lojas não seguem: aluguel,
  condomínio e energia se repetem todo mês. `data_pagamento` vazia é título
  que vence depois de dez/2026.

## Eventos plantados

Doze acontecimentos foram colocados de propósito para os painéis
encontrarem. O arquivo `dados/eventos_plantados.json` diz onde está cada
um e com quais números (é o gabarito):

| Id | O que é |
|---|---|
| E1 | Loja nova (L10) que distorce o ano contra ano |
| E2 | Reforma de duas semanas na L04 em mar/2026 |
| E3 | Saída da gerente da L06 e queda de jun a ago/2026 |
| E4 | Vendedor da L03 com desconto acima da política (ago–out/2026) |
| E5 | Aluguel da L07 lançado em dobro em mai/2026 |
| E6 | SKU mais procurado da OI26 comprado de menos: ruptura na rede toda |
| E7 | SKU de pouca saída da PV25 comprado demais: pior sell-through e sobra para o outlet |
| E8 | Jeans vende G e GG muito acima da grade padrão de compra (P 20, M 35, G 30, GG 15) |
| E9 | Serviço da sede partido em notas logo abaixo da alçada de R$ 5 mil (jul–nov/2026, FIN-02) |
| E10 | Fornecedor de fachada: cadastrado em mar/2026, valores redondos, notas 1, 2, 3... (FIN-02) |
| E11 | Nota de mercadoria da PV26 paga duas vezes |
| E12 | Nota de R$ 189,73 digitada como R$ 18.973,00 (fev/2026) |

## Banco SQL

`python -I casos/comum/carregar_sqlite.py` carrega os CSVs em
`dados/arvoredo.db` (SQLite, sem instalar nada), com os tipos do gerador:
dinheiro em centavos, percentuais em pontos-base, datas em texto ISO. Os casos
04 e 05 rodam as consultas de `casos/04-compras/sql/` e `casos/05-release/sql/`
sobre esse banco.

## Casos

Os casos 01 a 05 têm `painel.src.html` e `build.py`; `python -I build.py` grava um
`index.html` autocontido. O caso 06 tem `gerar_pbip.py`, que grava o projeto Power BI
e a página do caso (ver `casos/06-powerbi/README.md`).

| Caso | Pasta | O que mostra |
|---|---|---|
| 01 | `casos/01-dre` | DRE comparativo 2026 x 2025, ponte por grupo, mapa loja x mês |
| 02 | `casos/02-vendas-metas` | Meta x realizado, calendário diário, ranking de vendedores |
| 03 | `casos/03-estoque` | Cobertura, ruptura, transferências sugeridas e outlet |
| 04 | `casos/04-compras` | Plano de compras (OTB) por categoria e grade, em SQL |
| 05 | `casos/05-release` | Release de resultados trimestral no formato das grandes varejistas |
| 06 | `casos/06-powerbi` | DRE em Power BI: projeto PBIP com Power Query, modelo estrela, 27 medidas DAX e 3 páginas |

O caso 05 confere no build que a receita de vendas é igual à conta 1.1 da DRE
em cada loja × mês e que a consulta de manchete (`sql/05_manchete.sql`) bate com
a soma das vendas. A página refaz a manchete e mostra o selo quando confere. A
ponte de margem separa mix, desconto e custo, e os três somam exatamente a variação.

## Site

`site/` monta a página inicial e junta os casos em `docs/`, a pasta que o
GitHub Pages publica:

```bash
cd site
node capturar_miniaturas.js   # fotos do primeiro quadro de cada caso (puppeteer-core + Chrome)
python -I build.py            # grava ../docs/
```

Cada caso ganha um link de volta para o início. O build para se algum evento
do gabarito não for achado por nenhum caso.

## Estrutura

```
gerador/   gerar_base.py e testes
dados/     CSVs gerados (não versionados; regerar pelo seed)
casos/     um caso por pasta; comum/ tem a dica e o carregador SQLite
site/      página inicial, miniaturas e build do site
docs/      site gerado (GitHub Pages)
```
