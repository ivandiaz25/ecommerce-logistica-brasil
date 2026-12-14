-- ¿Un primer pedido tardío se asocia con menos recompra?
-- Ventana fija de 180 días y solo primeros pedidos anteriores a feb-2018, para que
-- todos los clientes tengan el mismo tiempo de observación (la base termina en ago-2018).
WITH ordenados AS (
    SELECT customer_unique_id, fecha_compra, entregado_tarde, review_score,
           ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY fecha_compra) AS n_pedido,
           LEAD(fecha_compra) OVER (PARTITION BY customer_unique_id ORDER BY fecha_compra) AS siguiente_compra
    FROM pedidos_entregados
)
SELECT CASE WHEN entregado_tarde THEN 'primer pedido tarde' ELSE 'primer pedido a tiempo' END AS primera_experiencia,
       COUNT(*)                                                         AS clientes,
       SUM(CASE WHEN siguiente_compra <= fecha_compra + INTERVAL 180 DAY THEN 1 ELSE 0 END) AS recompran_180d,
       ROUND(100.0 * AVG(CASE WHEN siguiente_compra <= fecha_compra + INTERVAL 180 DAY
                              THEN 1 ELSE 0 END), 2)                    AS pct_recompra_180d,
       ROUND(AVG(review_score), 2)                                      AS nota_primer_pedido
FROM ordenados
WHERE n_pedido = 1
  AND fecha_compra < DATE '2018-02-01'
GROUP BY ALL
ORDER BY primera_experiencia;
