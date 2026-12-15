"""Experimento descartado: predecir el retraso al momento de la compra.  Uso: python -m src.modelo_retraso

Se deja en el repositorio porque el resultado negativo también informa: con lo que se sabe antes del
despacho (ruta, vendedor, categoría, flete, peso, fecha prometida y calendario), LightGBM apenas supera
a la tasa histórica de retraso de la ruta. Separación temporal: entrenamiento hasta dic-2017, prueba ene-ago 2018.
"""
import json
from pathlib import Path

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import KFold

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FIG = ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "resultados"
AZUL, NARANJA, TINTA, TINTA2, GRILLA = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
CORTE = pd.Timestamp("2018-01-01")
SEMILLA = 42


def estilo():
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.dpi": 150, "font.size": 10, "font.family": "DejaVu Sans",
        "axes.edgecolor": GRILLA, "axes.labelcolor": TINTA2, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlecolor": TINTA, "axes.titlelocation": "left", "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.6,
        "xtick.color": TINTA2, "ytick.color": TINTA2, "legend.frameon": False})


def construir_tabla() -> pd.DataFrame:
    o = pd.read_csv(RAW / "olist_orders_dataset.csv", parse_dates=[
        "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"])
    o = o[(o.order_status == "delivered") & o.order_delivered_customer_date.notna()]
    o = o[o.order_delivered_customer_date >= o.order_purchase_timestamp]
    it = pd.read_csv(RAW / "olist_order_items_dataset.csv")
    pr = pd.read_csv(RAW / "olist_products_dataset.csv")
    se = pd.read_csv(RAW / "olist_sellers_dataset.csv")
    cu = pd.read_csv(RAW / "olist_customers_dataset.csv")
    it = it.merge(pr, on="product_id", how="left")
    it["volumen_cm3"] = it.product_length_cm * it.product_height_cm * it.product_width_cm
    agg = it.sort_values("price").groupby("order_id").agg(
        n_items=("order_item_id", "count"), valor=("price", "sum"), flete=("freight_value", "sum"),
        n_vendedores=("seller_id", "nunique"), peso_g=("product_weight_g", "sum"), volumen_cm3=("volumen_cm3", "sum"),
        vendedor=("seller_id", "last"), categoria=("product_category_name", "last"))
    d = o.merge(agg, left_on="order_id", right_index=True).merge(cu, on="customer_id")
    d = d.merge(se.rename(columns={"seller_id": "vendedor"}), on="vendedor", how="left")
    d["tarde"] = (d.order_delivered_customer_date.dt.normalize() > d.order_estimated_delivery_date.dt.normalize()).astype(int)
    d["dias_prometidos"] = (d.order_estimated_delivery_date - d.order_purchase_timestamp).dt.days
    d["mes"] = d.order_purchase_timestamp.dt.month
    d["dia_semana"] = d.order_purchase_timestamp.dt.dayofweek
    d["hora"] = d.order_purchase_timestamp.dt.hour
    d["mismo_estado"] = (d.customer_state == d.seller_state).astype(int)
    d["ruta"] = d.seller_state + "-" + d.customer_state
    d["flete_sobre_valor"] = d.flete / d.valor.clip(lower=1)
    return d


def codificar_objetivo(tr, te, col, k=20):
    """Tasa histórica de retraso por categoría (suavizada). En entrenamiento, fuera de pliegue."""
    prior = tr.tarde.mean()
    def tabla(df):
        g = df.groupby(col).tarde.agg(["sum", "count"])
        return (g["sum"] + k * prior) / (g["count"] + k)
    oof = pd.Series(np.nan, index=tr.index)
    for a, b in KFold(5, shuffle=True, random_state=SEMILLA).split(tr):
        t = tabla(tr.iloc[a]); oof.iloc[b] = tr.iloc[b][col].map(t).fillna(prior).to_numpy()
    return oof, te[col].map(tabla(tr)).fillna(prior)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = construir_tabla()
    tr = d[d.order_purchase_timestamp < CORTE].copy(); te = d[d.order_purchase_timestamp >= CORTE].copy()

    def cod(col, k=20):
        prior = tr.tarde.mean()
        def tabla(df):
            g = df.groupby(col).tarde.agg(["sum", "count"]); return (g["sum"] + k * prior) / (g["count"] + k)
        oof = pd.Series(np.nan, index=tr.index)
        for a, b in KFold(5, shuffle=True, random_state=SEMILLA).split(tr):
            oof.iloc[b] = tr.iloc[b][col].map(tabla(tr.iloc[a])).fillna(prior).to_numpy()
        return oof, te[col].map(tabla(tr)).fillna(prior)
    for col in ["vendedor", "ruta", "customer_state", "seller_state", "categoria", "customer_city"]:
        tr[f"tasa_{col}"], te[f"tasa_{col}"] = cod(col)
    cols = ["dias_prometidos", "n_items", "valor", "flete", "flete_sobre_valor", "n_vendedores", "peso_g", "volumen_cm3",
            "mes", "dia_semana", "hora", "mismo_estado"] + [c for c in tr.columns if c.startswith("tasa_")]
    modelo = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=100,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=SEMILLA,
                                verbose=-1, n_jobs=1).fit(tr[cols], tr.tarde)
    p = modelo.predict_proba(te[cols])[:, 1]; y = te.tarde.to_numpy(); p_ruta = te.tasa_ruta.to_numpy()
    res = {"roc_auc_modelo": round(roc_auc_score(y, p), 4), "roc_auc_tasa_ruta": round(roc_auc_score(y, p_ruta), 4),
           "pr_auc_modelo": round(average_precision_score(y, p), 4), "pr_auc_tasa_ruta": round(average_precision_score(y, p_ruta), 4),
           "pct_tarde_prueba": round(y.mean() * 100, 2)}
    json.dump(res, open(OUT / "experimento_retraso_compra.json", "w", encoding="utf-8"), indent=2)
    print(res)


if __name__ == "__main__":
    main()
