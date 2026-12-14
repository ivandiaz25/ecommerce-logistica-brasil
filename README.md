# Puntualidad de entregas y satisfacción del cliente en un e-commerce brasileño

**Análisis SQL + dashboard interactivo · 96.470 pedidos reales · Olist, 2016-2018**

[Ver el dashboard en vivo](https://ivandiaz25.github.io/dashboards/logistica/) · [Ver el caso de estudio en el portafolio](https://ivandiaz25.github.io/proyectos/ecommerce-logistica.html)

> **En dos minutos.** César Ávila tomó los datos públicos del marketplace brasileño Olist y respondió una pregunta operativa: dónde se incumple la fecha de entrega prometida y cuánto le cuesta eso a la empresa. Los pedidos que llegan tarde reciben reseñas negativas (1 o 2 estrellas) en el 62,9 % de los casos, frente al 9,5 % de los que llegan a tiempo. El problema no está repartido de forma pareja: se concentra en la ruta São Paulo → Río de Janeiro, en los estados del Nordeste y en los picos de demanda de noviembre de 2017 y febrero-marzo de 2018.

![Reseñas negativas según la puntualidad](reports/figures/resenas_negativas_por_retraso.png)

---

## 1. Problema de negocio

En un marketplace, el vendedor despacha y una transportadora entrega, pero la reseña la recibe la plataforma. Un área de operaciones necesita saber tres cosas para decidir dónde intervenir:

1. ¿Qué tanto afecta un retraso a la calificación del cliente?
2. ¿El problema es general o se concentra en ciertas rutas, estados, meses o vendedores?
3. ¿Un mal primer pedido tiene consecuencias en la recompra?

## 2. Datos

| | |
|---|---|
| Fuente | [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle) |
| Licencia de los datos | CC BY-NC-SA 4.0 |
| Periodo | Septiembre de 2016 a agosto de 2018 |
| Tamaño | 99.441 pedidos, 112.650 ítems, 3.095 vendedores, 8 tablas relacionales |

El script `src/descargar_datos.py` baja los CSV desde una copia pública en GitHub, porque Kaggle exige iniciar sesión. Los archivos son los mismos de la fuente oficial.

## 3. Qué se hizo

**Carga y limpieza (ETL en DuckDB).** `src/etl.py` carga las ocho tablas y construye una tabla limpia de pedidos entregados. Los controles de calidad quedaron registrados en [`00_calidad_datos.csv`](reports/resultados/00_calidad_datos.csv):

- 555 pedidos tenían más de una reseña. Se conservó la respuesta más reciente con `ROW_NUMBER()`.
- 8 pedidos marcados como entregados no tenían fecha de entrega y se excluyeron.
- 610 productos no tenían categoría; se etiquetaron como `sin_categoria` en lugar de eliminarlos.
- En el 1,3 % de los pedidos participa más de un vendedor. Para esos casos se tomó como vendedor principal el del ítem de mayor precio.

**Consultas SQL.** La carpeta [`sql/`](sql) tiene ocho consultas, una por pregunta. Usan CTEs, funciones de ventana (`RANK`, `ROW_NUMBER`, `LAG`, promedios móviles y sumas acumuladas) y agregaciones condicionales. Están escritas en el dialecto de DuckDB, que es muy cercano al de PostgreSQL.

**Estadística.** La nota es una variable ordinal de 1 a 5, así que la diferencia entre pedidos tardíos y puntuales se evaluó con la prueba U de Mann-Whitney en lugar de una prueba t. La recompra se comparó con una prueba z de dos proporciones.

**Dashboard.** [`dashboard/index.html`](dashboard/index.html) es una página estática con filtros por estado y por rango de meses. Lee agregados mensuales que exporta `src/analisis.py`, así que pesa pocos KB y se puede publicar en GitHub Pages sin servidor.

## 4. Resultados

### Un retraso de pocos días basta para dañar la reseña

| Entrega frente a la fecha prometida | Pedidos | Nota promedio | Reseñas de 1-2 estrellas |
|---|---:|---:|---:|
| 15 o más días antes | 34.939 | 4,31 | 9,3 % |
| 1 a 14 días antes | 53.705 | 4,26 | 9,6 % |
| El día prometido | 1.292 | 4,01 | 13,0 % |
| 1 a 3 días tarde | 1.870 | 3,28 | 32,4 % |
| 4 a 7 días tarde | 1.802 | 2,09 | 68,1 % |
| 8 a 14 días tarde | 1.478 | 1,67 | 80,4 % |
| 15 o más días tarde | 1.384 | 1,72 | 78,5 % |

La nota media pasa de 4,28 en pedidos puntuales a 2,26 en pedidos tardíos. La prueba de Mann-Whitney da p < 0,001 con una correlación biserial por rangos de 0,64, que es un efecto grande. Llegar antes de lo prometido casi no mejora la nota: entre 1 y 15 días de anticipación la diferencia es mínima.

### El retraso se concentra en rutas y estados concretos

- En promedio, Olist promete 24,4 días y entrega en 12,5. Aun con esa holgura, el 6,8 % de los pedidos llega tarde.
- **Alagoas (21,4 %), Maranhão (17,4 %) y Sergipe (15,2 %)** tienen las tasas más altas. São Paulo, Paraná y Minas Gerais están por debajo del 5 %.
- **La ruta São Paulo → Río de Janeiro** suma 8.154 pedidos con 14,1 % de retraso. Son 1.152 pedidos tardíos, casi tantos como los de São Paulo → São Paulo (1.428), que mueve casi cuatro veces más volumen.

![Retraso por estado](reports/figures/retraso_por_estado.png)

### Los picos de demanda rompen la promesa

El porcentaje de pedidos tardíos subió a 12,4 % en noviembre de 2017 (Black Friday), y a 14,1 % y 19,0 % en febrero y marzo de 2018. En el resto del periodo osciló entre 1 % y 7,5 %.

![Tendencia mensual](reports/figures/tendencia_mensual.png)

### Vendedores: la concentración es sobre todo de volumen

El 10 % de los vendedores con más pedidos tardíos explica el 73,9 % de los retrasos, pero también despacha el 63,3 % de todos los pedidos. La lectura correcta no es "hay unos pocos vendedores malos", sino que los grandes vendedores tienen una tasa algo mayor: 7,9 % frente a 4,8 % del resto. Entre los 205 vendedores con 100 pedidos o más, la mediana es 5,7 % y el percentil 90 es 11,5 %.

![Concentración por vendedor](reports/figures/pareto_vendedores.png)

### Recompra: diferencia pequeña pero consistente

Para que todos los clientes tuvieran el mismo tiempo de observación, se tomaron solo los primeros pedidos anteriores a febrero de 2018 y una ventana de 180 días. Volvió a comprar el 3,08 % de quienes recibieron su primer pedido a tiempo y el 2,26 % de quienes lo recibieron tarde (z = 2,43; p = 0,015). Es una asociación, no una prueba de causalidad, y el nivel de recompra es bajo en ambos grupos.

## 5. Recomendaciones

1. **Revisar el acuerdo de servicio de la ruta SP → RJ.** Es el mayor foco de pedidos tardíos en términos absolutos y tiene una tasa tres veces mayor que la de SP → SP.
2. **Recalcular la fecha prometida para el Nordeste** con la distribución real de tiempos de entrega por estado, en lugar de un margen uniforme.
3. **Planificar capacidad logística antes de los picos.** Noviembre y el primer trimestre concentraron los peores meses.
4. **Seguimiento de vendedores con un indicador de puntualidad.** Un umbral natural es el percentil 90 (11,5 % de pedidos tardíos) entre vendedores con volumen relevante.
5. **Avisar al cliente cuando el pedido viene con retraso.** Las reseñas negativas pasan de 13 % a 32 % con apenas 1 a 3 días de retraso. Un aviso a tiempo es la intervención más barata para probar con un experimento A/B.

## 6. Limitaciones

- Solo se analizaron pedidos entregados. Los cancelados o no entregados no tienen fecha de entrega y quedan por fuera.
- Los últimos meses de la serie pueden subestimar el retraso, porque los pedidos que seguían en tránsito al momento del corte no aparecen.
- La reseña también refleja la calidad del producto. El análisis muestra asociación entre retraso y nota, no aísla el efecto causal.
- Los datos son de 2016-2018. Las cifras describen ese periodo, no la operación actual de Olist.

## 7. Próximos pasos

- Un modelo que estime, al momento de la compra, la probabilidad de que el pedido llegue tarde (ruta, vendedor, categoría, peso, mes).
- Incluir la distancia entre vendedor y cliente con la tabla de geolocalización.
- Una versión del tablero en Power BI con el mismo modelo de datos.

## 8. Estructura del repositorio

```
ecommerce-logistica-brasil/
├── dashboard/            tablero HTML (index.html + datos.js generado)
├── data/
│   ├── raw/              CSV originales (no se versionan)
│   └── processed/        base DuckDB generada por el ETL
├── reports/
│   ├── figures/          gráficos del análisis
│   └── resultados/       salida de cada consulta SQL en CSV
├── sql/                  consultas 01 a 08, una por pregunta de negocio
└── src/
    ├── descargar_datos.py
    ├── etl.py            carga, limpieza y controles de calidad
    └── analisis.py       ejecuta el SQL, pruebas estadísticas, figuras y datos del dashboard
```

## 9. Cómo ejecutarlo

```bash
git clone https://github.com/ivandiaz25/ecommerce-logistica-brasil.git
cd ecommerce-logistica-brasil
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m src.descargar_datos
python -m src.etl
python -m src.analisis
```

Para ver el dashboard en el computador, abrir `dashboard/index.html` en el navegador después de ejecutar `src.analisis`.

**Herramientas:** SQL (DuckDB), Python (pandas, SciPy, Matplotlib), JavaScript (Plotly.js).

---

Autor: **César Iván Ávila Díaz** · [Portafolio](https://ivandiaz25.github.io) · [GitHub](https://github.com/ivandiaz25) · ci.avila.diaz@gmail.com

Código bajo licencia MIT. Los datos pertenecen a Olist y se distribuyen bajo CC BY-NC-SA 4.0.
