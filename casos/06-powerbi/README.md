# Caso 06 · DRE em Power BI

A DRE da Arvoredo Moda (rede fictícia) como projeto do Power BI em formato
**PBIP**: o modelo e o relatório são arquivos de texto, versionados no Git.

## Abrir

1. Instale o Power BI Desktop (gratuito, Microsoft Store).
2. Abra `ArvoredoDRE.pbip`.
3. Na primeira atualização, escolha acesso **Anônimo** para
   `raw.githubusercontent.com`: os CSVs de `dados/` são públicos.
4. Confira os cartões com `numeros_esperados.md`.

Para ler os CSVs de uma pasta local em vez do GitHub, troque `Web.Contents`
por `File.Contents` nas consultas e aponte o parâmetro `CaminhoDados` para a
pasta.

## O que tem

- **Power Query:** lê os CSVs no padrão brasileiro e marca os lançamentos não
  recorrentes (histórico de reforma, ou documento que aparece pela 2ª vez).
- **Modelo estrela:** `fato_lancamento` ligada a `dim_calendario` (pela data da
  competência), `dim_loja` e `dim_conta`; `Linhas DRE` monta a DRE na matriz.
- **57 medidas DAX** (`medidas.dax`): 31 de cálculo (DRE, ano anterior, variação,
  % da receita líquida, EBITDA ajustado e vendas mesmas lojas) e 26 de apresentação
  (títulos, comparações e cores que mudam com o filtro).
- **3 páginas:** DRE, Lojas e Lançamentos, com segmentação de ano, trimestre e
  loja.
- **Dica ao passar o mouse:** nas barras e na tabela de lojas, a loja com receita,
  peso na rede, EBITDA e margem contra o ano anterior; na linha do EBITDA, o mês
  contra o mesmo mês do ano anterior.

## Gerar de novo

```bash
python -I gerar_pbip.py
```

Copia as 4 tabelas da base para `dados/`, grava o projeto, `medidas.dax`,
`numeros_esperados.md` e a página `index.html` do portfólio. Os arquivos do
relatório seguem os esquemas oficiais da Microsoft (`microsoft/json-schemas`).

Conferido no Power BI Desktop em 08/12/2026: com o ano em 2026, os cartões e a
DRE batem com `numeros_esperados.md` (prints de cada página em `prints/`).
