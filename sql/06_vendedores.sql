-- Concentración del problema en vendedores: ¿pocos vendedores explican muchos retrasos?
WITH vendedores AS (
    SELECT vendedor_principal                                       AS vendedor,
           COUNT(*)                                                 AS pedidos,
           SUM(CASE WHEN entregado_tarde THEN 1 ELSE 0 END)         AS pedidos_tarde,
           AVG(review_score)                                        AS nota
    FROM pedidos_entregados
    GROUP BY vendedor_principal
),
acumulado AS (
    SELECT *,
           SUM(pedidos_tarde) OVER (ORDER BY pedidos_tarde DESC, vendedor
                                    ROWS UNBOUNDED PRECEDING)      AS tarde_acumulado,
           SUM(pedidos_tarde) OVER ()                               AS tarde_total,
           ROW_NUMBER() OVER (ORDER BY pedidos_tarde DESC, vendedor) AS posicion,
           COUNT(*) OVER ()                                         AS total_vendedores
    FROM vendedores
)
SELECT posicion,
       ROUND(100.0 * posicion / total_vendedores, 2)               AS pct_vendedores,
       ROUND(100.0 * tarde_acumulado / tarde_total, 2)             AS pct_retrasos_acumulado
FROM acumulado
WHERE posicion IN (10, 25, 50, 100, 200, 300, 500)
ORDER BY posicion;
