-- 01 · Desempenho de cada produto em cada loja, nas coleções de Outono-Inverno.
-- Uma linha por loja × produto: o que chegou, o que vendeu, o que foi para o outlet.
-- Liquidação = último mês da coleção (o mês de fim_venda).
WITH prod AS (
    SELECT sku, categoria, colecao, preco_tabela, custo_unitario,
           substr(fim_venda, 1, 7) AS mes_liquidacao
    FROM dim_produto
    WHERE colecao IN ('OI25', 'OI26')
),
venda AS (
    SELECT v.id_loja, v.sku,
           SUM(v.quantidade) AS pecas,
           SUM(CASE WHEN substr(v.data, 1, 7) <> p.mes_liquidacao THEN v.quantidade ELSE 0 END) AS pecas_preco_cheio,
           SUM(v.valor_bruto) AS bruto,
           SUM(v.valor_desconto) AS desconto,
           SUM(v.valor_liquido) AS receita,
           SUM(v.custo_total) AS cmv
    FROM fato_venda v
    JOIN prod p USING (sku)
    GROUP BY v.id_loja, v.sku
),
devolucao AS (
    SELECT id_loja, sku, SUM(quantidade) AS pecas, SUM(valor) AS valor, SUM(custo) AS custo
    FROM fato_devolucao
    WHERE sku IN (SELECT sku FROM prod)
    GROUP BY id_loja, sku
),
entrada AS (
    SELECT id_loja, sku, SUM(quantidade) AS pecas
    FROM fato_entrada_estoque
    WHERE sku IN (SELECT sku FROM prod)
    GROUP BY id_loja, sku
),
transferencia AS (
    SELECT id_loja, sku, SUM(pecas) AS pecas
    FROM (
        SELECT id_loja_destino AS id_loja, sku, quantidade AS pecas
        FROM fato_transferencia WHERE data_recebimento IS NOT NULL
        UNION ALL
        SELECT id_loja_origem, sku, -quantidade
        FROM fato_transferencia
    )
    GROUP BY id_loja, sku
),
outlet AS (
    SELECT id_loja, sku, SUM(quantidade) AS pecas, SUM(valor_custo) AS custo
    FROM fato_saida_outlet
    GROUP BY id_loja, sku
),
pares AS (
    SELECT id_loja, sku FROM entrada
    UNION
    SELECT id_loja, sku FROM venda
)
SELECT pa.id_loja, pa.sku, p.categoria, p.colecao,
       COALESCE(e.pecas, 0)                          AS recebido_cd,
       COALESCE(t.pecas, 0)                          AS transferencia_liquida,
       COALESCE(v.pecas, 0) - COALESCE(d.pecas, 0)   AS vendido,
       COALESCE(v.pecas_preco_cheio, 0)              AS vendido_preco_cheio,
       COALESCE(v.receita, 0) - COALESCE(d.valor, 0) AS receita,
       COALESCE(v.cmv, 0) - COALESCE(d.custo, 0)     AS cmv,
       COALESCE(v.bruto, 0)                          AS bruto,
       COALESCE(v.desconto, 0)                       AS desconto,
       COALESCE(o.pecas, 0)                          AS outlet,
       COALESCE(o.custo, 0)                          AS outlet_custo,
       p.preco_tabela, p.custo_unitario
FROM pares pa
JOIN prod p USING (sku)
LEFT JOIN entrada e       USING (id_loja, sku)
LEFT JOIN transferencia t USING (id_loja, sku)
LEFT JOIN venda v         USING (id_loja, sku)
LEFT JOIN devolucao d     USING (id_loja, sku)
LEFT JOIN outlet o        USING (id_loja, sku)
ORDER BY pa.id_loja, pa.sku
