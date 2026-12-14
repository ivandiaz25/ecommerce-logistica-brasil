-- Evolución mensual con promedio móvil de 3 meses
WITH mensual AS (
    SELECT mes_compra,
           COUNT(*)                                                  AS pedidos,
           100.0 * AVG(CASE WHEN entregado_tarde THEN 1 ELSE 0 END)   AS pct_tarde,
           AVG(review_score)                                         AS nota_promedio
    FROM pedidos_entregados
    GROUP BY mes_compra
)
SELECT mes_compra,
       pedidos,
       ROUND(pct_tarde, 2)                                           AS pct_tarde,
       ROUND(AVG(pct_tarde) OVER (ORDER BY mes_compra
                                  ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS pct_tarde_movil_3m,
       ROUND(nota_promedio, 2)                                       AS nota_promedio,
       pedidos - LAG(pedidos) OVER (ORDER BY mes_compra)             AS variacion_pedidos
FROM mensual
WHERE mes_compra >= DATE '2017-01-01'   -- 2016 tiene meses sueltos con pocos pedidos
ORDER BY mes_compra;
