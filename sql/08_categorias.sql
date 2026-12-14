-- Categorías con más pedidos tardíos y su efecto en la nota
SELECT categoria,
       COUNT(*)                                                       AS pedidos,
       ROUND(100.0 * AVG(CASE WHEN entregado_tarde THEN 1 ELSE 0 END), 1) AS pct_tarde,
       ROUND(AVG(review_score), 2)                                    AS nota_promedio,
       ROUND(AVG(valor_flete), 1)                                     AS flete_promedio_brl
FROM pedidos_entregados
GROUP BY categoria
HAVING COUNT(*) >= 1000
ORDER BY pct_tarde DESC;
