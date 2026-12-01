-- 04 · Estoque de fim de mês e saída para o outlet, por loja e mês (todas as lojas, todos os meses).
WITH meses AS (
    SELECT DISTINCT competencia AS mes FROM dim_calendario
),
grade AS (
    SELECT l.id_loja, m.mes FROM dim_loja l CROSS JOIN meses m
),
estoque AS (
    SELECT id_loja, competencia AS mes,
           SUM(valor_custo) AS estoque_custo, SUM(quantidade) AS estoque_pecas
    FROM fato_estoque_mensal
    GROUP BY id_loja, mes
),
outlet AS (
    SELECT id_loja, substr(data, 1, 7) AS mes, SUM(valor_custo) AS outlet_custo
    FROM fato_saida_outlet
    GROUP BY id_loja, mes
)
SELECT g.id_loja, g.mes,
       COALESCE(e.estoque_custo, 0) AS estoque_custo,
       COALESCE(e.estoque_pecas, 0) AS estoque_pecas,
       COALESCE(o.outlet_custo, 0)  AS outlet_custo
FROM grade g
LEFT JOIN estoque e USING (id_loja, mes)
LEFT JOIN outlet o  USING (id_loja, mes)
ORDER BY g.id_loja, g.mes
