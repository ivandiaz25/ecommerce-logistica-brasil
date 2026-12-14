"""Descarga los 8 CSV de Olist que usa el proyecto.

Fuente oficial: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (CC BY-NC-SA 4.0).
Kaggle exige iniciar sesión, así que el script usa una copia pública idéntica en GitHub.
Si se prefiere la fuente oficial, basta con descargar el zip de Kaggle y copiar los CSV en data/raw/.
"""
from pathlib import Path
from urllib.request import urlretrieve

MIRROR = ("https://raw.githubusercontent.com/spdrio/"
          "Brazilian-E-Commerce-Public-Dataset-by-Olist/master/files/")
FILES = [
    "olist_customers_dataset.csv", "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv", "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv", "olist_products_dataset.csv",
    "olist_sellers_dataset.csv", "product_category_name_translation.csv",
]
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = RAW / name
        if target.exists():
            print(f"ya existe: {name}")
            continue
        urlretrieve(MIRROR + name, target)
        print(f"descargado: {name} ({target.stat().st_size / 1e6:.1f} MB)")
