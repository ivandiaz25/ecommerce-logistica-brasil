"""Modelo de reseña negativa: qué pedidos recibirán 1 o 2 estrellas, estimado al momento de la entrega.

Uso:  python -m src.modelo_resena

Pregunta de negocio: el análisis descriptivo muestra que el retraso dispara las reseñas negativas.
¿Puede el equipo de servicio al cliente saber, apenas se entrega un pedido, a quién llamar antes de
que escriba una mala reseña?

- Variables conocidas al momento de la entrega: retraso frente a la fecha prometida, días de entrega,
  número de ítems y de vendedores, valor, flete, peso, ruta y la tasa histórica de reseñas negativas
  del vendedor y de la categoría (calculadas solo con datos de entrenamiento).
- Separación temporal: entrenamiento con compras hasta dic-2017, prueba con ene-ago 2018.
- Referencia simple: marcar solo los pedidos que llegaron tarde.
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
    estilo(); OUT.mkdir(parents=True, exist_ok=True)
    d = construir_tabla()
    rv = pd.read_csv(RAW / "olist_order_reviews_dataset.csv", parse_dates=["review_answer_timestamp"])
    rv = rv.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")
    d = d.merge(rv[["order_id", "review_score"]], on="order_id")
    d["negativa"] = (d.review_score <= 2).astype(int)
    d["dias_entrega"] = (d.order_delivered_customer_date - d.order_purchase_timestamp).dt.total_seconds() / 86400
    d["retraso_dias"] = (d.order_delivered_customer_date.dt.normalize() - d.order_estimated_delivery_date.dt.normalize()).dt.days
    tr = d[d.order_purchase_timestamp < CORTE].copy(); te = d[d.order_purchase_timestamp >= CORTE].copy()

    def cod(col, k=30):
        prior = tr.negativa.mean()
        def tabla(df):
            g = df.groupby(col).negativa.agg(["sum", "count"]); return (g["sum"] + k * prior) / (g["count"] + k)
        oof = pd.Series(np.nan, index=tr.index)
        for a, b in KFold(5, shuffle=True, random_state=SEMILLA).split(tr):
            oof.iloc[b] = tr.iloc[b][col].map(tabla(tr.iloc[a])).fillna(prior).to_numpy()
        return oof, te[col].map(tabla(tr)).fillna(prior)
    for col in ["vendedor", "categoria", "ruta"]:
        tr[f"neg_{col}"], te[f"neg_{col}"] = cod(col)
    cols = ["retraso_dias", "tarde", "dias_entrega", "dias_prometidos", "n_items", "n_vendedores", "valor", "flete",
            "flete_sobre_valor", "peso_g", "mismo_estado", "neg_vendedor", "neg_categoria", "neg_ruta"]
    modelo = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=100,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=SEMILLA,
                                verbose=-1, n_jobs=1).fit(tr[cols], tr.negativa)
    p = modelo.predict_proba(te[cols])[:, 1]; y = te.negativa.to_numpy()
    orden = np.argsort(-p); cap = np.cumsum(y[orden]) / y.sum()
    frac = np.arange(1, len(y) + 1) / len(y)
    k10 = int(round(0.10 * len(y)))
    # Referencia: llamar solo a pedidos tardíos (en el orden de su retraso)
    solo_tarde = te.tarde.to_numpy() == 1
    cap_tarde = y[solo_tarde].sum() / y.sum(); frac_tarde = solo_tarde.mean()
    k_tarde = int(solo_tarde.sum())
    imp = pd.Series(modelo.booster_.feature_importance("gain"), index=cols)
    res = {"entrenamiento": {"pedidos": int(len(tr)), "pct_negativas": round(tr.negativa.mean() * 100, 2),
                             "periodo": f"{tr.order_purchase_timestamp.min().date()} a {tr.order_purchase_timestamp.max().date()}"},
           "prueba": {"pedidos": int(len(te)), "pct_negativas": round(te.negativa.mean() * 100, 2),
                      "periodo": f"{te.order_purchase_timestamp.min().date()} a {te.order_purchase_timestamp.max().date()}"},
           "roc_auc": round(roc_auc_score(y, p), 4), "pr_auc": round(average_precision_score(y, p), 4),
           "captura_top10_pct": round(cap[k10 - 1] * 100, 1), "precision_top10_pct": round(y[orden][:k10].mean() * 100, 1),
           "solo_tardios": {"pct_pedidos": round(frac_tarde * 100, 1), "captura_pct": round(cap_tarde * 100, 1),
                            "precision_pct": round(y[solo_tarde].mean() * 100, 1)},
           "modelo_mismo_volumen_que_tardios": {"captura_pct": round(cap[k_tarde - 1] * 100, 1),
                                                "precision_pct": round(y[orden][:k_tarde].mean() * 100, 1)},
           "importancia_top": (imp / imp.sum() * 100).sort_values(ascending=False).head(6).round(1).to_dict()}
    json.dump(res, open(OUT / "modelo_resena.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=1))

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.plot(frac * 100, cap * 100, color=AZUL, lw=2)
    ax.plot([0, 100], [0, 100], color=TINTA2, lw=1, ls=":")
    ax.scatter([frac_tarde * 100], [cap_tarde * 100], color=NARANJA, s=50, zorder=3, marker="D")
    ax.annotate(f"Llamar solo a los pedidos tardíos\n({frac_tarde * 100:.0f} % de pedidos, {cap_tarde * 100:.0f} % de las reseñas negativas)",
                (frac_tarde * 100, cap_tarde * 100), xytext=(24, 12), fontsize=8.5, color=NARANJA,
                arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.8))
    ax.scatter([10], [cap[k10 - 1] * 100], color=AZUL, s=40, zorder=3)
    ax.annotate(f"Con el modelo, llamando al 10 %\nse alcanza el {cap[k10 - 1] * 100:.0f} %",
                (10, cap[k10 - 1] * 100), xytext=(16, 84), fontsize=9, color=AZUL,
                arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.8))
    ax.set_xlabel("% de pedidos contactados, de mayor a menor riesgo"); ax.set_ylabel("% de reseñas negativas anticipadas")
    ax.set_title("A quién llamar apenas se entrega el pedido")
    ax.set_xlim(0, 100); ax.set_ylim(0, 102)
    fig.text(0.01, 0.01, "Pedidos de ene-ago 2018, no usados para entrenar.", fontsize=7.5, color=TINTA2)
    fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(FIG / "modelo_resena_captura.png"); plt.close(fig)


if __name__ == "__main__":
    main()
