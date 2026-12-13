# Checklist Operativo — Unidad 5 (`sies-bogota-bigdata-u5`)

- [x] **Fase 0**: Auditoría de `Actividad 4 - Entrega final`, entorno aislado Python 3.11 + Java 11, repositorio Git y gobernanza SDD (`AGENTS.md`, `spec_entrega_5.md`).
- [x] **Fase 1**: Ingestor resiliente CKAN 24M (`2024-11`..`2026-10`, `243,924` filas crudas), exclusión por SHA-256 del recurso duplicado `9b317edd` y armonización de *schema drift* / encodings (`CP850`/`Latin-1`/`UTF-8-SIG`) y fechas mixtas (`2025-07` / `2025-08`).
- [x] **Fase 2**: Pipeline PySpark `Bronze → Silver → Gold` con proyección, `BroadcastHashJoin`, `20` shuffle partitions (`2×` núcleos) + `24` particiones Parquet `anio/mes`, cuarentena JSONL (`792` filas), conservación exacta (`243,132` válidas) y `.persist()`/`.unpersist()`.
- [x] **Fase 3**: Benchmark comparativo (5 motores con 100 % equivalencia; `2.07x` aceleración Spark Opt vs. Naive), pruebas de escalabilidad `1x–8x` (hasta `1,945,056` filas, `0` OOM) y orquestación Prefect 3 (`@flow`/`@task`).
- [x] **Fase 4**: Dashboard Ejecutivo HTML standalone (`dashboard/Dashboard_Ejecutivo_SIES_U5.html`, 4 filtros + 7 gráficos Plotly + tabla accesible) y Notebook maestro Google Colab (`notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb`).
- [x] **Fase 5**: Reporte Técnico PDF (`docs/Reporte_Tecnico_Final_U5.pdf`, 10 páginas), Presentación PPTX (`presentacion/Sustentacion_Ejecutiva_U5.pptx`, 13 slides), Guion de Video (`docs/Guion_Video_Sustentacion_U5.md`, 4/4/4 min) y `README.md`.
- [x] **Fase 6**: Corrida End-to-End 24M reales completada, suite TDD `pytest -v` (`13/13` aprobadas, 0 omitidas), commit limpio en `main` y sincronización de gobernanza raíz.
