-- 04 · Plano de compras (open to buy) do Outono-Inverno 2027, por categoria.
-- Usa as tabelas desempenho (consulta 01) e ruptura (consulta 02), base OI26.
-- Parâmetros: :crescimento, :sobra (parte da compra que se aceita mandar ao outlet)
-- e :inflacao (aumento de custo, repassado ao preço). Coleção nova: estoque inicial zero.
--   demanda          = vendido + venda perdida por ruptura
--   venda planejada  = demanda × (1 + crescimento)
--   compra (peças)   = venda planejada ÷ (1 − sobra)
--   compra a custo   = compra × custo médio × (1 + inflação)
WITH categoria AS (
    SELECT d.categoria,
           COUNT(DISTINCT d.sku)                         AS skus,
           SUM(d.recebido_cd)                            AS comprado,
           SUM(d.recebido_cd * d.custo_unitario)         AS comprado_custo,
           SUM(d.vendido)                                AS vendido,
           SUM(COALESCE(r.venda_perdida, 0))             AS venda_perdida,
           SUM(d.receita)                                AS receita
    FROM desempenho d
    LEFT JOIN ruptura r USING (id_loja, sku)
    WHERE d.colecao = 'OI26'
    GROUP BY d.categoria
),
plano AS (
    SELECT categoria, skus, comprado, comprado_custo, vendido, venda_perdida,
           vendido + venda_perdida                                    AS demanda,
           ROUND((vendido + venda_perdida) * (1 + :crescimento))     AS venda_planejada,
           ROUND(comprado_custo * 1.0 / comprado * (1 + :inflacao))  AS custo_medio,
           ROUND(receita * 1.0 / vendido * (1 + :inflacao))          AS receita_por_peca
    FROM categoria
)
SELECT categoria, skus, comprado, comprado_custo, vendido, venda_perdida, demanda,
       venda_planejada,
       ROUND(venda_planejada / (1 - :sobra))                          AS compra_pecas,
       custo_medio,
       ROUND(venda_planejada / (1 - :sobra)) * custo_medio           AS compra_custo,
       venda_planejada * receita_por_peca                             AS receita_planejada,
       venda_planejada * custo_medio                                  AS cmv_planejado
FROM plano
ORDER BY compra_custo DESC
