"""Carga los CSV de Olist en una base DuckDB, limpia y deja tablas listas para análisis.

Ejecutar con:  python -m src.etl
Crea data/processed/olist.duckdb con:
  - tablas crudas (prefijo raw_)
  - vista limpia de pedidos entregados (pedidos_entregados)
  - un informe de calidad de datos en reports/resultados/00_calidad_datos.csv
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "processed" / "olist.duckdb"
OUT = ROOT / "reports" / "resultados"

TABLES = {
    "raw_orders": "olist_orders_dataset.csv",
    "raw_items": "olist_order_items_dataset.csv",
    "raw_payments": "olist_order_payments_dataset.csv",
    "raw_reviews": "olist_order_reviews_dataset.csv",
    "raw_customers": "olist_customers_dataset.csv",
    "raw_sellers": "olist_sellers_dataset.csv",
    "raw_products": "olist_products_dataset.csv",
    "raw_category_translation": "product_category_name_translation.csv",
}


def load_raw(con: duckdb.DuckDBPyConnection) -> None:
    for table, file in TABLES.items():
        con.execute(f"""
            CREATE OR REPLACE TABLE {table} AS
            SELECT * FROM read_csv_auto('{(RAW / file).as_posix()}', header = true)
        """)


def build_clean_tables(con: duckdb.DuckDBPyConnection) -> None:
    # Una reseña por pedido: hay pedidos con varias reseñas; se conserva la más reciente.
    con.execute("""
        CREATE OR REPLACE TABLE reviews AS
        SELECT order_id, review_score, review_creation_date
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id
                                         ORDER BY review_answer_timestamp DESC) AS rn
            FROM raw_reviews
        ) WHERE rn = 1
    """)

    # Resumen de ítems por pedido: valor, flete, número de vendedores y vendedor principal.
    con.execute("""
        CREATE OR REPLACE TABLE order_summary AS
        SELECT order_id,
               COUNT(*)                         AS n_items,
               SUM(price)                       AS valor_productos,
               SUM(freight_value)               AS valor_flete,
               COUNT(DISTINCT seller_id)        AS n_vendedores,
               ARG_MAX(seller_id, price)        AS vendedor_principal,
               ARG_MAX(product_id, price)       AS producto_principal
        FROM raw_items
        GROUP BY order_id
    """)

    # Pedidos entregados con tiempos válidos. Se excluyen registros inconsistentes
    # (entrega anterior a la compra) y pedidos sin fecha de entrega.
    con.execute("""
        CREATE OR REPLACE TABLE pedidos_entregados AS
        SELECT o.order_id,
               c.customer_unique_id,
               c.customer_state                                   AS estado_cliente,
               s.seller_state                                     AS estado_vendedor,
               os.vendedor_principal,
               COALESCE(t.product_category_name_english,
                        p.product_category_name, 'sin_categoria') AS categoria,
               o.order_purchase_timestamp                         AS fecha_compra,
               DATE_TRUNC('month', o.order_purchase_timestamp)    AS mes_compra,
               DATE_DIFF('day', o.order_purchase_timestamp,
                         o.order_delivered_customer_date)         AS dias_entrega,
               DATE_DIFF('day', o.order_purchase_timestamp,
                         o.order_estimated_delivery_date)         AS dias_prometidos,
               DATE_DIFF('day', CAST(o.order_estimated_delivery_date AS DATE),
                         CAST(o.order_delivered_customer_date AS DATE)) AS dias_retraso,
               CAST(o.order_delivered_customer_date AS DATE)
                 > CAST(o.order_estimated_delivery_date AS DATE)  AS entregado_tarde,
               os.n_items, os.valor_productos, os.valor_flete, os.n_vendedores,
               r.review_score
        FROM raw_orders o
        JOIN raw_customers c  USING (customer_id)
        JOIN order_summary os USING (order_id)
        LEFT JOIN raw_sellers s  ON s.seller_id = os.vendedor_principal
        LEFT JOIN raw_products p ON p.product_id = os.producto_principal
        LEFT JOIN raw_category_translation t USING (product_category_name)
        LEFT JOIN reviews r USING (order_id)
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_delivered_customer_date >= o.order_purchase_timestamp
    """)


def data_quality_report(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        COPY (
            SELECT 'pedidos totales' AS control, COUNT(*) AS valor FROM raw_orders
            UNION ALL SELECT 'pedidos con estado delivered',
                   COUNT(*) FILTER (WHERE order_status = 'delivered') FROM raw_orders
            UNION ALL SELECT 'delivered sin fecha de entrega',
                   COUNT(*) FILTER (WHERE order_status = 'delivered'
                                    AND order_delivered_customer_date IS NULL) FROM raw_orders
            UNION ALL SELECT 'entrega registrada antes de la compra',
                   COUNT(*) FILTER (WHERE order_delivered_customer_date < order_purchase_timestamp)
                   FROM raw_orders
            UNION ALL SELECT 'pedidos con más de una reseña',
                   COUNT(*) FROM (SELECT order_id FROM raw_reviews GROUP BY order_id HAVING COUNT(*) > 1)
            UNION ALL SELECT 'reseñas duplicadas descartadas',
                   (SELECT COUNT(*) FROM raw_reviews) - (SELECT COUNT(*) FROM reviews)
            UNION ALL SELECT 'productos sin categoría',
                   COUNT(*) FILTER (WHERE product_category_name IS NULL) FROM raw_products
            UNION ALL SELECT 'pedidos entregados en la tabla limpia', COUNT(*) FROM pedidos_entregados
            UNION ALL SELECT 'pedidos entregados sin reseña',
                   COUNT(*) FILTER (WHERE review_score IS NULL) FROM pedidos_entregados
        ) TO '{(OUT / "00_calidad_datos.csv").as_posix()}' (HEADER, DELIMITER ',')
    """)


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB_PATH)) as con:
        load_raw(con)
        build_clean_tables(con)
        data_quality_report(con)
        n = con.execute("SELECT COUNT(*) FROM pedidos_entregados").fetchone()[0]
    print(f"Base creada en {DB_PATH.relative_to(ROOT)} | pedidos entregados limpios: {n:,}")


if __name__ == "__main__":
    main()
