# Especificación Técnica Formal — Unidad 5 (`spec_entrega_5.md`)

## 1. Alcance y Objetivos
Consolidar el proyecto integrador de **Herramientas de Big Data** (SIES / Línea 123 Bogotá) mediante un sistema productivo **End-to-End** que endurece el prototipo de Unidad 4 (`Actividad 4 - Entrega final`), escala a **24 meses reales consecutivos (`2024-11` a `2026-10`)**, aplica optimizaciones verificables de **PySpark**, se orquesta con **Prefect 3**, y entrega un ecosistema listo para **GitHub** y **Google Colab**.

### Integrantes
- Andres Eduardo Parra Charris
- Cristian Alonso Cardona Vega
- John Harold Diaz Gonzalez
- Luis Felipe Mora Lobo
- John David Gonzalez Alzate

---

## 2. Contrato de Datos — Ventana de 24 Meses Reales (`2024-11` a `2026-10`)
- **Fuente oficial**: Portal de Datos Abiertos Bogotá (CKAN API, paquete `llamadas-de-urgencias-y-emergencias-que-ingresan-a-traves-de-la-linea-123`).
- **Auditoría de integridad CKAN**: El recurso `9b317edd` rotulado *"OCTUBRE 2024"* apunta erróneamente al archivo `llamadas_123_noviembre_2024.csv`. Se excluye explícitamente para evitar duplicación de mes y se fija la ventana continua **`2024-11-01` ≤ fecha < `2026-11-01`** (730 días calendario, 2 ciclos anuales completos: *Año 1* `2024-11..2025-10` y *Año 2* `2025-11..2026-10`).
- **Resolución de *Schema Drift***:
  1. Nombres de columna: `PRIORIDAD FINAL` (archivos 2024–2025 temprano) → `PRIORIDAD_FINAL`.
  2. Columnas faltantes: `RECEPCION` ausente en `2026-10` → proyección temprana a las 4 columnas de dominio (`FECHA_INICIO_DESPLAZAMIENTO_MOVIL`, `CODIGO_LOCALIDAD`, `TIPO_INCIDENTE`, `PRIORIDAD_FINAL`).
  3. Codificación y saltos de línea: detección automática `utf-8-sig` / `utf-8` / `cp850` / `latin-1` y normalización de `\r` / `\r\n` → `\n`.
  4. Formatos de fecha mixtos: `yyyy-MM-dd HH:mm:ss`, `dd/MM/yyyy HH:mm:ss`, `dd/MM/yyyy HH:mm`, `yyyy-MM-dd`.
  5. Catálogo de `TIPO_INCIDENTE`: unificación de formato código (`HERIDO - HERIDOS ACCIDENTALES`) y formato texto completo 2024 (`Heridos Accidentales`, `Acompañamiento Evento`) hacia las 23 categorías canónicas de U4.
- **Reglas de cuarentena (`cuarentena_u5.jsonl`)**: Rechazo de filas con fecha no interpretable, fecha fuera de `[2024-11-01, 2026-11-01)`, o `CODIGO_LOCALIDAD` fuera de `1..20`. Conservación matemática estricta: `filas_entrada == filas_validas + filas_cuarentena`.

---

## 3. Contrato de Optimizaciones PySpark
1. **Broadcast Joins**: Tres tablas dimensionales pequeñas (`dim_localidad` 20 filas, `dim_tipo` ~50 filas, `dim_prioridad` ~10 filas) unidas vía `F.broadcast()`. Evidencia obligatoria de `BroadcastHashJoin` en `data/gold/spark_physical_plan.txt`.
2. **Particionamiento óptimo**: `spark.sql.shuffle.partitions = max(4, min(24, 2 * cpu_count))` (2–3× núcleos) + escritura Silver en Parquet Snappy particionado físicamente por `anio` y `mes`.
3. **Proyección y Caché Selectiva**: Lectura con `StructType` explícito y proyección temprana de columnas; `.persist(StorageLevel.MEMORY_AND_DISK)` exclusivamente en `df_silver` durante la materialización de los cubos Gold, seguido de `.unpersist()` en `finally:`.

---

## 4. Contrato de Benchmarks, Orquestación y Entregables
- **Orquestación**: Prefect 3 (`@flow` + `@task` con `retries=2` y manejo de excepciones de dominio).
- **Benchmark comparativo 24M**: `PySpark Optimizado` vs `PySpark Sin Optimizar` (`SortMergeJoin` + 200 particiones + CSV + sin caché) vs `Polars` vs `Pandas` vs `SQLite` en `Q1_mes_hora`, `Q2_localidad_mes`, `Q3_tipo_mes`, verificando equivalencia numérica exacta.
- **Escalabilidad**: Ensayo controlado `1x`, `2x`, `4x`, `8x` (hasta ~1.85M filas) sin errores de memoria.
- **Entregables finales (alineados con `repo_final_big_data.png` y Guía U5)**:
  1. `README.md` con instrucciones de despliegue Colab/Local, justificación técnica y sección de evidencia visual en **Google Colab (no Databricks)**.
  2. Código modular ejecutable en Google Colab (`notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb`) y orquestado con Prefect (`src/orchestration/prefect_pipeline.py`), publicado en GitHub (`github.com/apc939/sies-bogota-bigdata-u5`).
  3. Reporte Técnico PDF (`docs/Reporte_Tecnico_Final_U5.pdf`).
  4. Dashboard Ejecutivo interactivo (`dashboard/Dashboard_Ejecutivo_SIES_U5.html` + panel Colab `ipywidgets`) alimentado por cubos Gold de PySpark, con filtros dinámicos y 7 vistas (6 de U4 + comparativo interanual YoY).
  5. Presentación (`presentacion/Sustentacion_Ejecutiva_U5.pptx`) y guion cronometrado de video (`docs/Guion_Video_Sustentacion_U5.md`) en estructura 4 / 4 / 4 min (máx. 12 min).
