-- Rutas estado vendedor -> estado cliente con volumen relevante y peor puntualidad
WITH rutas AS (
    SELECT estado_vendedor || ' → ' || estado_cliente               AS ruta,
           estado_vendedor = estado_cliente                         AS mismo_estado,
           COUNT(*)                                                 AS pedidos,
           100.0 * AVG(CASE WHEN entregado_tarde THEN 1 ELSE 0 END)  AS pct_tarde,
           AVG(dias_entrega)                                        AS dias_entrega,
           AVG(review_score)                                        AS nota
    FROM pedidos_entregados
    WHERE estado_vendedor IS NOT NULL
    GROUP BY ALL
)
SELECT ruta, mismo_estado, pedidos,
       ROUND(pct_tarde, 1)    AS pct_tarde,
       ROUND(dias_entrega, 1) AS dias_entrega_promedio,
       ROUND(nota, 2)         AS nota_promedio,
       ROUND(pedidos * pct_tarde / 100.0) AS pedidos_tarde
FROM rutas
WHERE pedidos >= 300
ORDER BY pedidos_tarde DESC
LIMIT 15;
