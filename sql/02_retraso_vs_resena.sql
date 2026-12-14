-- ¿Cuánto cae la satisfacción según el retraso frente a la fecha prometida?
WITH tramos AS (
    SELECT *,
           CASE
               WHEN dias_retraso <= -15 THEN '1. 15+ días antes'
               WHEN dias_retraso <= -1  THEN '2. 1-14 días antes'
               WHEN dias_retraso = 0    THEN '3. el día prometido'
               WHEN dias_retraso <= 3   THEN '4. 1-3 días tarde'
               WHEN dias_retraso <= 7   THEN '5. 4-7 días tarde'
               WHEN dias_retraso <= 14  THEN '6. 8-14 días tarde'
               ELSE                          '7. 15+ días tarde'
           END AS tramo_retraso
    FROM pedidos_entregados
)
SELECT tramo_retraso,
       COUNT(*)                                                    AS pedidos,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)          AS pct_pedidos,
       ROUND(AVG(review_score), 2)                                 AS nota_promedio,
       ROUND(100.0 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS pct_resenas_negativas
FROM tramos
GROUP BY tramo_retraso
ORDER BY tramo_retraso;
