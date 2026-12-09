# Caso 07 · Orçamento de pessoal

Orçamento de pessoal da UFMT, da UFMS e da UFG de jan/2020 a mai/2026, com dado
público do governo federal: previsto (dotação), comprometido (empenhado),
realizado (liquidado) e projetado. Para comparar com uma empresa com carteira
assinada, o caso traz também o orçamento de pessoal de 2026 da Arvoredo Moda,
a rede fictícia dos outros casos.

## Fonte

Raio-X da Administração Pública Federal (SEGES/MGI), um retrato por mês:
https://repositorio.dados.gov.br/seges/raio-x/

Os meses de jun/2024 a jun/2025 não foram publicados. Em mar/2026 o arquivo mudou
de formato e passou a trazer só a despesa primária; para a série comparar igual,
a contribuição patronal intraorçamentária sai de todos os meses (fica em
`dados/financeiro_fora.csv`). Os dados só têm totais, nenhum dado de pessoa.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `extrair.py` | Lê os zips do Raio-X e grava `dados/*.csv` (rodar à parte: `python -I extrair.py <pasta dos zips>`) |
| `analise.py` | Série, projeção, teste do método, quadro, comparação e conferências |
| `arvoredo.py` | Orçamento CLT 2026 da rede fictícia; confere a DRE com a folha |
| `gerar_excel.py` | `conferencia.xlsx` só com fórmulas; `--conferir` compara com o Python |
| `recalcular.ps1` | Abre a planilha numa instância nova do Excel, recalcula e salva |
| `gerar_pbip.py` | Projeto do Power BI (`OrcamentoPessoal.pbip`), `medidas.dax` e `numeros_esperados.md` |
| `build.py` | Roda tudo, confere e grava `index.html` |

## Gerar de novo

```bash
python -I build.py
```

Se o Excel estiver instalado, o build recalcula `conferencia.xlsx` e para se
algum número da planilha não bater com o Python ao centavo.

## Power BI

Abra `OrcamentoPessoal.pbip` no Power BI Desktop. Na primeira atualização,
escolha acesso **Anônimo** para `raw.githubusercontent.com`. Os cartões têm de
mostrar os números de `numeros_esperados.md`. Conferido no Power BI Desktop em
08/12/2026: os cartões batem (prints em `prints/`).

Ao passar o mouse: na linha e nas colunas, o mês (dotação, % empenhado,
% liquidado e liquidado no mês contra o mês anterior); nas barras, o elemento da
despesa (peso no total, empenhado e pago); na tabela das 66, a universidade
(custo por servidor contra a média, servidores e liquidado do pessoal ativo).

## Método da projeção

Projeção do ano = liquidado acumulado até o último mês publicado ÷ média da
fatia que esse mesmo mês teve no liquidado de dezembro, nos anos em que os dois
foram publicados (2020 a 2023). Testado nesses anos, projetando cada um com a
média dos outros: o erro ficou entre −3,9% e +5,0%.
