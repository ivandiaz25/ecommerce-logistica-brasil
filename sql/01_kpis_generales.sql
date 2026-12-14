-- KPIs de la operación de entregas (solo pedidos entregados)
SELECT
    COUNT(*)                                             AS pedidos,
    COUNT(DISTINCT customer_unique_id)                   AS clientes,
    ROUND(SUM(valor_productos), 0)                       AS ventas_brl,
    ROUND(AVG(dias_entrega), 1)                          AS dias_entrega_promedio,
    ROUND(MEDIAN(dias_entrega), 1)                       AS dias_entrega_mediana,
    ROUND(AVG(dias_prometidos), 1)                       AS dias_prometidos_promedio,
    ROUND(100.0 * AVG(CASE WHEN entregado_tarde THEN 1 ELSE 0 END), 2) AS pct_tarde,
    ROUND(AVG(review_score), 2)                          AS nota_promedio,
    ROUND(100.0 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 2) AS pct_resenas_negativas
FROM pedidos_entregados;
