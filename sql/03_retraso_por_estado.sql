-- Desempeño por estado del cliente, con ranking (función de ventana)
WITH por_estado AS (
    SELECT estado_cliente,
           COUNT(*)                                                  AS pedidos,
           ROUND(100.0 * AVG(CASE WHEN entregado_tarde THEN 1 ELSE 0 END), 2) AS pct_tarde,
           ROUND(AVG(dias_entrega), 1)                               AS dias_entrega_promedio,
           ROUND(AVG(dias_prometidos - dias_entrega), 1)             AS holgura_promedio_dias,
           ROUND(AVG(valor_flete / NULLIF(valor_productos, 0)) * 100, 1) AS flete_pct_valor,
           ROUND(AVG(review_score), 2)                               AS nota_promedio
    FROM pedidos_entregados
    GROUP BY estado_cliente
)
SELECT *,
       RANK() OVER (ORDER BY pct_tarde DESC) AS ranking_retraso
FROM por_estado
WHERE pedidos >= 100
ORDER BY ranking_retraso;
