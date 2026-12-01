-- 01 · Vendas por loja e mês: receita, cupons (clientes), peças, desconto, custo e devoluções.
-- Receita = valor líquido de desconto, igual à conta 1.1 da DRE.
WITH venda AS (
    SELECT id_loja, substr(data, 1, 7) AS mes,
           SUM(valor_liquido)  AS receita,
           SUM(item = 1)       AS cupons,
           SUM(quantidade)     AS pecas,
           SUM(valor_bruto)    AS bruto,
           SUM(valor_desconto) AS desconto,
           SUM(custo_total)    AS custo
    FROM fato_venda
    GROUP BY id_loja, mes
),
devolucao AS (
    SELECT id_loja, substr(data, 1, 7) AS mes,
           SUM(valor) AS devolucao, SUM(custo) AS devolucao_custo
    FROM fato_devolucao
    GROUP BY id_loja, mes
)
SELECT v.id_loja, v.mes, v.receita, v.cupons, v.pecas, v.bruto, v.desconto, v.custo,
       COALESCE(d.devolucao, 0)       AS devolucao,
       COALESCE(d.devolucao_custo, 0) AS devolucao_custo
FROM venda v
LEFT JOIN devolucao d USING (id_loja, mes)
ORDER BY v.id_loja, v.mes
