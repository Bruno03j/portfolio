-- 02 · Vendas por mês, loja e categoria, para o mix e a ponte de margem.
-- bruto = preço de tabela × peças; custo = custo das peças vendidas.
SELECT substr(v.data, 1, 7) AS mes, v.id_loja, p.categoria,
       SUM(v.valor_liquido)  AS receita,
       SUM(v.valor_bruto)    AS bruto,
       SUM(v.valor_desconto) AS desconto,
       SUM(v.custo_total)    AS custo,
       SUM(CASE WHEN substr(v.data, 1, 7) = substr(p.fim_venda, 1, 7)
                THEN v.valor_liquido ELSE 0 END) AS receita_liquidacao
FROM fato_venda v
JOIN dim_produto p USING (sku)
GROUP BY mes, v.id_loja, p.categoria
ORDER BY mes, v.id_loja, p.categoria
