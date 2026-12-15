# SIES 123 Bogotá · Sistema End-to-End de Analítica de Emergencias (Unidad 5)

**Universidad de La Sabana** · **Herramientas de Big Data** · Docente: **Hugo Franco Triana**  
**Integrantes:** Andres Eduardo Parra Charris, Cristian Alonso Cardona Vega, John Harold Diaz Gonzalez, Luis Felipe Mora Lobo, John David Gonzalez Alzate

Sistema productivo End-to-End que endurece y escala el prototipo de Unidad 4 hacia una arquitectura modular en **PySpark 3.5 + Prefect 3**, procesando **24 meses reales consecutivos** (`2024-11` a `2026-10`) de despachos móviles de la Línea 123 de Bogotá y alimentando un **Dashboard Ejecutivo Dual** (HTML interactivo standalone + panel en **Google Colab**).

---

## Arquitectura End-to-End

```mermaid
flowchart LR
    CKAN["Datos Abiertos Bogotá (24 CSV)"] --> T1["Prefect @task: Ingesta + Schema Drift"]
    T1 --> RAW["data/raw/ & data/staging/"]
    RAW --> T2["Prefect @task: PySpark Silver<br/>(Proyección + Broadcast Joins + 2-3x Particiones)"]
    T2 --> QUAR["data/quarantine/cuarentena_u5.jsonl"]
    T2 --> SILV["data/silver/ Parquet anio=/mes="]
    SILV --> T3["Prefect @task: PySpark Gold<br/>(.persist -> Cubos + YoY -> .unpersist)"]
    SILV --> T4["Prefect @task: Benchmark 5 Motores + Estrés 1x-8x"]
    T3 --> T5["Dashboard Ejecutivo Dual<br/>(HTML Filtros Cliente + Panel Colab)"]
    T3 --> T6["Reporte Técnico PDF + PPTX + Guion 4/4/4"]
    T4 --> T6
```

---

## Instrucciones de Despliegue y Ejecución

### Opción A — Ejecución en Google Colab (Entorno Oficial de Validación)
> Este proyecto se valida en **Google Colab** (no Databricks), conforme a los lineamientos finales del curso (`repo_final_big_data.png`).

1. Abre [`notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb`](notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb) en Google Colab (desde el repositorio [`https://github.com/apc939/sies-bogota-bigdata-u5.git`](https://github.com/apc939/sies-bogota-bigdata-u5.git)).
2. Ejecuta **Entorno de ejecución → Ejecutar todas**.
3. El cuaderno instala las dependencias necesarias, ejecuta el flujo **Prefect 3** completo, valida el plan físico de PySpark (`BroadcastHashJoin`), muestra los benchmarks y despliega el panel interactivo `ipywidgets`.

### Opción B — Ejecución Local (Python 3.11 + OpenJDK 11)
```bash
git clone https://github.com/apc939/sies-bogota-bigdata-u5.git
cd sies-bogota-bigdata-u5
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Ejecutar pipeline completo orquestado con Prefect 3 (24 meses reales)
python -m src.orchestration.prefect_pipeline

# 2. Verificar suite TDD completa
pytest -v
```

---

## Justificación Técnica de Optimizaciones Aplicadas

1. **Broadcast Joins (`F.broadcast`)**: Las tablas dimensionales `dim_localidad` (`20` filas), `dim_tipo` y `dim_prioridad` pesan `< 1 MB`. Difundirlas explícitamente evita *shuffles* costosos sobre la tabla de hechos de 24 meses (`BroadcastHashJoin` verificado en `data/gold/spark_physical_plan.txt`).
2. **Particionamiento Óptimo (`2–3×` núcleos + `anio/mes`)**: Se reemplaza el valor por defecto `spark.sql.shuffle.partitions=200` por `20` particiones ajustadas al hardware disponible, evitando fragmentación excesiva de tareas pequeñas, y se persiste la capa Silver en **Parquet Snappy** particionado físicamente por `anio` y `mes` (`24` particiones).
3. **Proyección Temprana y Esquema Explícito**: Se define `StructType` explícito en la lectura Bronze (evitando doble escaneo de `inferSchema`) y se proyectan únicamente las 4 columnas de dominio (`FECHA_INICIO_DESPLAZAMIENTO_MOVIL`, `CODIGO_LOCALIDAD`, `TIPO_INCIDENTE`, `PRIORIDAD_FINAL`).
4. **Caché Selectiva (`.persist()` / `.unpersist()`)**: Se cachea en `MEMORY_AND_DISK` únicamente `df_silver` al materializar los 7 cubos Gold y el análisis interanual YoY, liberando memoria explícitamente en bloque `finally:`.
5. **Orquestación Prefect 3 y Manejo de *Schema Drift***: Flujo `@flow`/`@task` con reintentos y excepciones de dominio (`try-except`) que resuelve variaciones reales de Datos Abiertos Bogotá (`PRIORIDAD FINAL` vs. `PRIORIDAD_FINAL`, encodings `CP850`/`Latin-1`/`UTF-8-SIG`, ausencia de `RECEPCION` en `2026-10` y exclusión por SHA-256 del recurso duplicado `9b317edd`).

---

## Métricas Verificadas y Benchmark (24 Meses Reales)

- **Volumen procesado (24 meses reales `2024-11` a `2026-10`):** `243,924` entradas → `243,132` válidos en Silver Parquet (`24` particiones `anio/mes`) + `792` en cuarentena JSONL (`conservacion_verificada = True`).
- **Aceleración PySpark Optimizado vs. Sin Optimizar:** `2.07x` en consultas agregadas 24M.
- **Escalabilidad verificada (`1x–8x`):** hasta `1,945,056` registros (~192 meses equivalentes) en `0.68 s` con `0` errores de memoria.
- **Comparativo Interanual (YoY):** Año 1 `129,024` vs. Año 2 `114,108` (`-11.56%`).


| Motor / Configuración | Tiempo Medio (s) | Desv. Est. (s) | RSS Pico (MiB) | Equivalencia |
|---|---:|---:|---:|---|
| Polars (Lazy Parquet) | 0.013 | 0.003 | 1,789.8 | Sí |
| PySpark Optimizado | 0.643 | 0.129 | 1,568.5 | Sí |
| Pandas (CSV) | 0.077 | 0.007 | 1,832.0 | Sí |
| SQLite (Indexado) | 0.059 | 0.001 | 1,718.3 | Sí |
| PySpark Sin Optimizar | 1.332 | 0.124 | 1,932.2 | Sí |

---

## Evidencia Visual en Google Colab (no Databricks)

Ejecución verificada en **Google Colab** (2 núcleos, `shuffle_partitions = 4`, aceleración `2.83x` Spark Opt vs. Naive y `0` OOM hasta `8x` = `1,945,056` filas):

### 1. Flujo End-to-End Prefect 3 y Benchmarks (24 Meses Reales)
![Ejecución exitosa del flujo Prefect 3 y PySpark en Google Colab](docs/evidencias/colab_ejecucion_exitosa1.png)

### 2. Auditoría de Calidad (24 Meses) y Plan Físico (`BroadcastHashJoin`)
![Auditoría de conservación exacta y plan físico BroadcastHashJoin en Google Colab](docs/evidencias/colab_ejecucion_exitosa2.png)

### 3. Dashboard Ejecutivo Interactivo (`ipywidgets` + Cubo Gold PySpark)
![Dashboard Ejecutivo interactivo funcionando en Google Colab](docs/evidencias/colab_ejecucion_exitosa3.png)

---

## Mapa de Entregables

| Entregable | Ubicación | Descripción |
|---|---|---|
| Pipeline Orquestado | [`src/orchestration/prefect_pipeline.py`](src/orchestration/prefect_pipeline.py) | Flujo `@flow` / `@task` Prefect 3 end-to-end |
| Notebook Google Colab | [`notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb`](notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb) | Ejecución completa + panel `ipywidgets` en Colab |
| Dashboard Ejecutivo | [`dashboard/Dashboard_Ejecutivo_SIES_U5.html`](dashboard/Dashboard_Ejecutivo_SIES_U5.html) | Tablero HTML standalone con 4 filtros y 7 gráficos Plotly |
| Reporte Técnico PDF | [`docs/Reporte_Tecnico_Final_U5.pdf`](docs/Reporte_Tecnico_Final_U5.pdf) | Consolidado técnico APA 7 (U1–U5), benchmarks, escalabilidad e insights 24M |
| Presentación Ejecutiva | [`presentacion/Sustentacion_Ejecutiva_U5.pptx`](presentacion/Sustentacion_Ejecutiva_U5.pptx) | 15 diapositivas 16:9 autocontenidas con capturas reales (4 / 4 / 4 min) |
| Video de Sustentación | [`presentacion/Video_sustentacion_ejecutiva.mp4`](presentacion/Video_sustentacion_ejecutiva.mp4) | Sustentación ejecutiva grabada (`31 MB`, máx. 12 min) |
| Guion de Video | [`docs/Guion_Video_Sustentacion_U5.md`](docs/Guion_Video_Sustentacion_U5.md) | Guion cronometrado de referencia (máx. 12 min) |
| Suite TDD | [`tests/`](tests/) | Pruebas automatizadas `pytest` de ingesta, Spark, Prefect y entregables |
