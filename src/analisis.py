"""Ejecuta las consultas SQL, la prueba estadística y genera figuras y datos del dashboard.

Ejecutar con:  python -m src.analisis   (después de python -m src.etl)
"""
import json
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "olist.duckdb"
SQL_DIR = ROOT / "sql"
OUT = ROOT / "reports" / "resultados"
FIG = ROOT / "reports" / "figures"
DASH = ROOT / "dashboard"

# Paleta validada (categórica en orden fijo) y tintas de texto
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def style():
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.dpi": 150, "font.size": 10,
        "font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": INK2,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK,
        "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "xtick.color": INK2, "ytick.color": INK2, "legend.frameon": False,
    })


def run_sql_files(con) -> dict[str, pd.DataFrame]:
    results = {}
    for path in sorted(SQL_DIR.glob("*.sql")):
        df = con.execute(path.read_text(encoding="utf-8")).df()
        df.to_csv(OUT / f"{path.stem}.csv", index=False)
        results[path.stem] = df
        print(f"{path.name}: {len(df)} filas")
    return results


def test_late_vs_on_time(con) -> dict:
    """Mann-Whitney U: la nota es ordinal (1-5), así que no se asume normalidad."""
    df = con.execute("SELECT entregado_tarde, review_score FROM pedidos_entregados").df()
    late = df.loc[df.entregado_tarde, "review_score"]
    on_time = df.loc[~df.entregado_tarde, "review_score"]
    u, p = stats.mannwhitneyu(late, on_time, alternative="less")
    # tamaño del efecto: correlación biserial por rangos (r = 1 - 2U / (n1 n2))
    r_rb = 1 - 2 * u / (len(late) * len(on_time))
    return {"n_tarde": int(len(late)), "n_a_tiempo": int(len(on_time)),
            "nota_media_tarde": round(float(late.mean()), 2),
            "nota_media_a_tiempo": round(float(on_time.mean()), 2),
            "u": float(u), "p_valor": float(p), "efecto_biserial_rangos": round(float(r_rb), 3)}


def fig_delay_vs_review(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    labels = [t.split(". ", 1)[1] for t in df["tramo_retraso"]]
    colors = [BLUE if "antes" in l or "prometido" in l else ORANGE for l in labels]
    bars = ax.bar(labels, df["pct_resenas_negativas"], color=colors, width=0.6)
    for b, v in zip(bars, df["pct_resenas_negativas"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.0f} %", ha="center", color=INK, fontsize=9)
    ax.set_title("Reseñas de 1-2 estrellas según la puntualidad de la entrega")
    ax.set_ylabel("% de reseñas negativas")
    ax.tick_params(axis="x", labelrotation=20)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, max(df["pct_resenas_negativas"]) * 1.15)
    fig.text(0.01, 0.01, "Azul: entregado a tiempo · Naranja: entregado tarde. Fuente: Olist (2016-2018).",
             color=INK2, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIG / "resenas_negativas_por_retraso.png")
    plt.close(fig)


def fig_states(df: pd.DataFrame):
    d = df.sort_values("pct_tarde")
    fig, ax = plt.subplots(figsize=(7, 6.5))
    ax.barh(d["estado_cliente"], d["pct_tarde"], color=BLUE, height=0.65)
    national = None
    ax.set_title("Pedidos entregados después de la fecha prometida, por estado")
    ax.set_xlabel("% de pedidos tardíos")
    ax.grid(axis="y", visible=False)
    for y, (v, n) in enumerate(zip(d["pct_tarde"], d["pedidos"])):
        ax.text(v + 0.3, y, f"{v:.1f} %  ({n:,} ped.)".replace(",", "."), va="center", fontsize=7.5, color=INK2)
    ax.set_xlim(0, d["pct_tarde"].max() * 1.35)
    fig.tight_layout()
    fig.savefig(FIG / "retraso_por_estado.png")
    plt.close(fig)


def fig_monthly(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.plot(df["mes_compra"], df["pct_tarde"], color=BLUE, lw=2, label="% tardíos")
    ax.plot(df["mes_compra"], df["pct_tarde_movil_3m"], color=ORANGE, lw=2, ls="--",
            label="Promedio móvil 3 meses")
    ax.set_title("Puntualidad mes a mes")
    ax.set_ylabel("% de pedidos tardíos")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "tendencia_mensual.png")
    plt.close(fig)


def fig_pareto(con):
    """Curva acumulada de pedidos tardíos vs. pedidos totales por vendedor.

    Si los retrasos solo siguieran al volumen, ambas curvas coincidirían.
    """
    d = con.execute("""
        WITH v AS (SELECT vendedor_principal, COUNT(*) AS n,
                          SUM(CASE WHEN entregado_tarde THEN 1 ELSE 0 END) AS t
                   FROM pedidos_entregados GROUP BY 1)
        SELECT ROW_NUMBER() OVER (ORDER BY t DESC, n DESC, vendedor_principal) * 100.0
                 / COUNT(*) OVER () AS pct_vend,
               SUM(t) OVER (ORDER BY t DESC, n DESC, vendedor_principal ROWS UNBOUNDED PRECEDING) * 100.0
                 / SUM(t) OVER () AS pct_tarde,
               SUM(n) OVER (ORDER BY t DESC, n DESC, vendedor_principal ROWS UNBOUNDED PRECEDING) * 100.0
                 / SUM(n) OVER () AS pct_pedidos
        FROM v ORDER BY 1
    """).df()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(d["pct_vend"], d["pct_tarde"], color=ORANGE, lw=2)
    ax.plot(d["pct_vend"], d["pct_pedidos"], color=BLUE, lw=2)
    k = d.iloc[(d["pct_vend"] - 10).abs().argmin()]
    ax.scatter([k.pct_vend] * 2, [k.pct_tarde, k.pct_pedidos], color=[ORANGE, BLUE], s=36, zorder=3)
    ax.text(k.pct_vend + 2, k.pct_tarde + 1, f"{k.pct_tarde:.0f} % de los pedidos tardíos", color=INK, fontsize=9, va="bottom")
    ax.text(k.pct_vend + 2, k.pct_pedidos - 2, f"{k.pct_pedidos:.0f} % de todos los pedidos", color=INK, fontsize=9, va="top")
    ax.text(60, 88, "Pedidos tardíos acumulados", color=ORANGE, fontsize=9)
    ax.text(60, 70, "Pedidos totales acumulados", color=BLUE, fontsize=9)
    ax.set_title("Retrasos por vendedor: concentración frente a volumen")
    ax.set_xlabel("% de vendedores (ordenados por número de pedidos tardíos)")
    ax.set_ylabel("% acumulado")
    ax.set_xlim(0, 100); ax.set_ylim(0, 102)
    fig.tight_layout()
    fig.savefig(FIG / "pareto_vendedores.png")
    plt.close(fig)
    return {"pct_tardios_top10": round(float(k.pct_tarde), 1), "pct_pedidos_top10": round(float(k.pct_pedidos), 1)}


def test_repurchase(df: pd.DataFrame) -> dict:
    """Prueba z de dos proporciones sobre la recompra a 180 días."""
    x = df["recompran_180d"].to_numpy(float); n = df["clientes"].to_numpy(float)
    p = x.sum() / n.sum()
    z = (x[0] / n[0] - x[1] / n[1]) / np.sqrt(p * (1 - p) * (1 / n[0] + 1 / n[1]))
    return {"z": round(float(z), 2), "p_valor": round(float(2 * (1 - stats.norm.cdf(abs(z)))), 4)}


def export_dashboard_data(con):
    """Agregados por mes y estado: pocos KB, suficientes para filtrar en el navegador."""
    agg = con.execute("""
        SELECT strftime(mes_compra, '%Y-%m') AS mes, estado_cliente AS estado,
               COUNT(*) AS pedidos,
               SUM(CASE WHEN entregado_tarde THEN 1 ELSE 0 END) AS tarde,
               SUM(dias_entrega) AS dias_entrega_sum,
               SUM(review_score) AS nota_sum,
               SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) AS negativas,
               ROUND(SUM(valor_productos), 2) AS ventas
        FROM pedidos_entregados
        WHERE mes_compra BETWEEN '2017-01-01' AND '2018-08-01'
        GROUP BY ALL ORDER BY mes, estado
    """).df()
    tramos = con.execute("""
        SELECT estado_cliente AS estado,
               CASE WHEN dias_retraso <= -15 THEN '15+ días antes'
                    WHEN dias_retraso <= -1 THEN '1-14 días antes'
                    WHEN dias_retraso = 0 THEN 'Día prometido'
                    WHEN dias_retraso <= 3 THEN '1-3 días tarde'
                    WHEN dias_retraso <= 7 THEN '4-7 días tarde'
                    WHEN dias_retraso <= 14 THEN '8-14 días tarde'
                    ELSE '15+ días tarde' END AS tramo,
               strftime(mes_compra, '%Y-%m') AS mes,
               COUNT(*) AS pedidos, SUM(review_score) AS nota_sum,
               SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) AS negativas
        FROM pedidos_entregados
        WHERE mes_compra BETWEEN '2017-01-01' AND '2018-08-01'
        GROUP BY ALL
    """).df()
    payload = {"agregado": agg.to_dict(orient="records"), "tramos": tramos.to_dict(orient="records")}
    (DASH / "datos.js").write_text("window.DATOS = " + json.dumps(payload, ensure_ascii=False) + ";",
                                   encoding="utf-8")
    print(f"datos del dashboard: {len(agg)} filas mes-estado, {len(tramos)} filas de tramos")


def main():
    style()
    for d in (OUT, FIG, DASH):
        d.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        res = run_sql_files(con)
        test = test_late_vs_on_time(con)
        print("Prueba Mann-Whitney:", test)
        fig_delay_vs_review(res["02_retraso_vs_resena"])
        fig_states(res["03_retraso_por_estado"])
        fig_monthly(res["04_tendencia_mensual"])
        pareto = fig_pareto(con)
        recompra = test_repurchase(res["07_recompra_primera_experiencia"])
        print("Recompra:", recompra)
        export_dashboard_data(con)
    summary = {"prueba_mann_whitney": test, "pareto_vendedores_top10": pareto, "prueba_recompra_180d": recompra}
    (OUT / "resumen_estadistico.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")


if __name__ == "__main__":
    main()
