-- 03 · Curva de venda por tamanho, por loja × categoria × coleção.
-- Só venda a preço cheio (fora do mês de liquidação): na liquidação sobra a grade
-- que não vendeu, e ela distorce a curva de demanda.
SELECT v.id_loja, p.categoria, p.colecao, v.tamanho,
       SUM(v.quantidade) AS pecas
FROM fato_venda v
JOIN dim_produto p USING (sku)
WHERE p.colecao IN ('OI25', 'OI26')
  AND p.categoria <> 'Acessório'
  AND substr(v.data, 1, 7) <> substr(p.fim_venda, 1, 7)
GROUP BY v.id_loja, p.categoria, p.colecao, v.tamanho
ORDER BY v.id_loja, p.categoria, p.colecao, v.tamanho
