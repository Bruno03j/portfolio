-- 05 · Números de manchete de um trimestre (:ini a :fim, 'aaaa-mm') contra o mesmo trimestre do ano anterior.
-- Loja comparável no mês: aberta antes do primeiro dia do mesmo mês do ano anterior.
-- EBITDA: a base não tem depreciação, então o resultado operacional da DRE é o EBITDA.
WITH mes AS (
    SELECT DISTINCT competencia AS mes FROM dim_calendario WHERE competencia BETWEEN :ini AND :fim
),
mes_ant AS (
    SELECT mes, printf('%04d', CAST(substr(mes, 1, 4) AS INTEGER) - 1) || substr(mes, 5) AS mes_ant FROM mes
),
comparavel AS (
    SELECT m.mes, m.mes_ant, l.id_loja
    FROM mes_ant m
    JOIN dim_loja l ON l.data_abertura < m.mes_ant || '-01'
),
venda AS (
    SELECT id_loja, substr(data, 1, 7) AS mes, SUM(valor_liquido) AS receita
    FROM fato_venda
    GROUP BY id_loja, mes
),
lancamento AS (
    SELECT l.competencia AS mes, l.valor, l.historico, c.grupo,
           ROW_NUMBER() OVER (PARTITION BY l.documento ORDER BY l.data, l.id_lancamento) AS vez
    FROM fato_lancamento l
    JOIN dim_conta c USING (codigo_conta)
),
dre AS (
    SELECT l.* FROM lancamento l JOIN mes USING (mes)
)
SELECT
    (SELECT SUM(v.receita) FROM venda v JOIN mes USING (mes))                                          AS receita,
    (SELECT SUM(v.receita) FROM venda v JOIN mes_ant m ON v.mes = m.mes_ant)                         AS receita_ano_anterior,
    (SELECT SUM(v.receita) FROM comparavel c JOIN venda v ON v.id_loja = c.id_loja AND v.mes = c.mes)     AS receita_comparavel,
    (SELECT SUM(v.receita) FROM comparavel c JOIN venda v ON v.id_loja = c.id_loja AND v.mes = c.mes_ant) AS receita_comparavel_ano_anterior,
    (SELECT SUM(valor) FROM dre WHERE grupo IN ('Receita bruta', 'Deduções'))        AS receita_liquida,
    (SELECT SUM(valor) FROM dre WHERE grupo IN ('Receita bruta', 'Deduções', 'CMV')) AS lucro_bruto,
    (SELECT SUM(valor) FROM dre)                                                     AS ebitda,
    (SELECT SUM(valor) FROM dre WHERE NOT (historico LIKE 'Reforma%' OR vez > 1))     AS ebitda_ajustado
