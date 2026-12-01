-- 03 · DRE por loja, mês e conta, com os itens não recorrentes separados.
-- Não recorrente: reforma de loja (histórico "Reforma") e documento lançado mais de uma vez
-- (da segunda vez em diante que o mesmo documento aparece).
WITH lancamento AS (
    SELECT l.*, c.grupo,
           ROW_NUMBER() OVER (PARTITION BY l.documento ORDER BY l.data, l.id_lancamento) AS vez
    FROM fato_lancamento l
    JOIN dim_conta c USING (codigo_conta)
)
SELECT id_loja, competencia AS mes, codigo_conta, grupo,
       SUM(valor) AS valor,
       SUM(CASE WHEN historico LIKE 'Reforma%' OR vez > 1 THEN valor ELSE 0 END) AS nao_recorrente,
       GROUP_CONCAT(CASE WHEN historico LIKE 'Reforma%' THEN 'Reforma da loja'
                         WHEN vez > 1 THEN 'Documento ' || documento || ' lançado em dobro' END, '; ') AS motivo
FROM lancamento
GROUP BY id_loja, mes, codigo_conta, grupo
ORDER BY id_loja, mes, codigo_conta
