-- 02 · Ruptura e venda perdida, por loja × produto, a partir do saldo diário.
-- O saldo de cada dia é a soma acumulada de todos os movimentos (SUM ... OVER).
-- Dia de ruptura: a loja abriu (vendeu alguma coisa), o produto estava em venda
-- fora da liquidação, já tinha chegado à loja e o saldo do fim do dia era zero.
-- Venda perdida = dias de ruptura × venda média por dia com estoque.
WITH prod AS (
    SELECT sku, inicio_venda, fim_venda, substr(fim_venda, 1, 7) AS mes_liquidacao
    FROM dim_produto
    WHERE colecao IN ('OI25', 'OI26')
),
movimento AS (
    SELECT id_loja, sku, data, quantidade AS delta, 0 AS vendido FROM fato_entrada_estoque
    UNION ALL
    SELECT id_loja_origem, sku, data_envio, -quantidade, 0 FROM fato_transferencia
    UNION ALL
    SELECT id_loja_destino, sku, data_recebimento, quantidade, 0 FROM fato_transferencia
    WHERE data_recebimento IS NOT NULL
    UNION ALL
    SELECT id_loja, sku, data, -quantidade, quantidade FROM fato_venda
    UNION ALL
    SELECT id_loja, sku, data, quantidade, -quantidade FROM fato_devolucao
    UNION ALL
    SELECT id_loja, sku, data, -quantidade, 0 FROM fato_saida_outlet
),
movimento_dia AS (
    SELECT m.id_loja, m.sku, m.data, SUM(m.delta) AS delta, SUM(m.vendido) AS vendido
    FROM movimento m
    JOIN prod USING (sku)
    GROUP BY m.id_loja, m.sku, m.data
),
pares AS (
    SELECT id_loja, sku, MIN(data) AS primeiro_movimento
    FROM movimento_dia
    GROUP BY id_loja, sku
),
grade_dias AS (  -- um registro por loja, produto e dia, do primeiro movimento ao fim da venda
    SELECT pa.id_loja, pa.sku, c.data, p.inicio_venda, p.mes_liquidacao
    FROM pares pa
    JOIN prod p USING (sku)
    JOIN dim_calendario c ON c.data BETWEEN pa.primeiro_movimento AND p.fim_venda
),
saldo AS (
    SELECT g.id_loja, g.sku, g.data, g.inicio_venda, g.mes_liquidacao,
           COALESCE(m.vendido, 0) AS vendido,
           SUM(COALESCE(m.delta, 0)) OVER janela AS saldo,
           MAX(CASE WHEN m.delta > 0 THEN 1 ELSE 0 END) OVER janela AS ja_chegou
    FROM grade_dias g
    LEFT JOIN movimento_dia m USING (id_loja, sku, data)
    WINDOW janela AS (PARTITION BY g.id_loja, g.sku ORDER BY g.data)
),
loja_aberta AS (
    SELECT DISTINCT id_loja, data FROM fato_venda
),
dias_em_venda AS (
    SELECT s.*
    FROM saldo s
    JOIN loja_aberta a USING (id_loja, data)
    WHERE s.data >= s.inicio_venda
      AND substr(s.data, 1, 7) <> s.mes_liquidacao
      AND s.ja_chegou = 1
)
SELECT id_loja, sku,
       SUM(saldo = 0)                                     AS dias_ruptura,
       SUM(saldo > 0)                                     AS dias_com_estoque,
       SUM(CASE WHEN saldo > 0 THEN vendido ELSE 0 END)   AS vendido_com_estoque,
       ROUND(SUM(saldo = 0) * 1.0
             * SUM(CASE WHEN saldo > 0 THEN vendido ELSE 0 END)
             / MAX(SUM(saldo > 0), 1), 1)                 AS venda_perdida
FROM dias_em_venda
GROUP BY id_loja, sku
ORDER BY id_loja, sku
