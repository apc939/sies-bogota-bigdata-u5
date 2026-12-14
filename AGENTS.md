# AGENTS.md — Unidad 5: Caso Práctico Integrado Final (`sies-bogota-bigdata-u5`)

## 1. Propósito y Principios de Ingeniería
Este repositorio implementa el sistema productivo End-to-End de analítica de emergencias **SIES / Línea 123 Bogotá** (Universidad de La Sabana, Maestría en Analítica Aplicada — Herramientas de Big Data, Prof. Hugo Franco Triana), consolidando la evolución U1 → U5 bajo tres principios:
1. **Spec-Driven Development (SDD)**: Toda arquitectura, esquema, contrato y criterio de aceptación está especificado en `spec_entrega_5.md`.
2. **Test-Driven Development (TDD)**: Toda etapa del pipeline (ingesta, schema drift, Broadcast Joins, particionamiento, equivalencia multi-motor, flujo Prefect, HTML dashboard, PDF y PPTX) está cubierta por `tests/` y verificada con `pytest`.
3. **AI-Ready & Human-Ready**: Código modular en `src/`, excepciones de dominio explícitas, logging estructurado y trazabilidad continua en `checklist.md` y `bitacoraprogreso.md`.

---

## 2. Arquitectura del Repositorio
```text
sies-bogota-bigdata-u5/
├── README.md                                        # Guía de despliegue Colab/Local, justificación técnica y captura Colab
├── AGENTS.md                                        # Gobernanza técnica de U5 (este archivo)
├── spec_entrega_5.md                                # Especificación formal SDD
├── checklist.md                                     # Lista de verificación operativa U5
├── bitacoraprogreso.md                              # Bitácora técnica de avances U5
├── requirements.txt                                 # Stack Python 3.11 / Google Colab
├── pytest.ini                                       # Configuración pytest
├── src/
│   ├── config.py                                    # Rutas, ventana 24M (2024-11..2026-10), núcleos/particiones
│   ├── exceptions.py                                # Jerarquía de excepciones y logger estructurado
│   ├── catalogs.py                                  # Tablas de referencia pequeñas (<1 MB) para Broadcast Joins
│   ├── ingestion/ckan_ingestor.py                   # Ingesta 24M CKAN + lectura solo-lectura U3 + schema drift
│   ├── spark_pipeline/
│   │   ├── session.py                               # SparkSession optimizada (2-3x cores, AQE, Snappy)
│   │   ├── bronze_to_silver.py                      # Proyección, calidad, cuarentena JSONL, BroadcastHashJoin, Parquet anio/mes
│   │   └── silver_to_gold.py                        # .persist() -> cubos Gold + comparativo YoY + hallazgos -> .unpersist()
│   ├── benchmarks/engine_benchmark.py               # PySpark Opt vs Naive vs Polars vs Pandas vs SQLite + estrés 1x–8x
│   ├── visualization/                               # Gráficos Plotly, panel Colab ipywidgets y HTML standalone
│   ├── reporting/                                   # Generadores PDF (@media print), PPTX (13 slides), Guion y Notebook
│   └── orchestration/prefect_pipeline.py            # @flow y @task Prefect 3 end-to-end
├── notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb
├── tests/                                           # 4 suites pytest
├── dashboard/Dashboard_Ejecutivo_SIES_U5.html       # Dashboard Ejecutivo standalone interactivo
├── docs/
│   ├── Reporte_Tecnico_Final_U5.pdf                 # Reporte Técnico consolidado U1–U5
│   ├── Guion_Video_Sustentacion_U5.md               # Guion cronometrado 4/4/4 min (máx. 12 min)
│   ├── figuras/                                     # Gráficos PNG de alta resolución
│   └── evidencias/colab_ejecucion_exitosa{1..3}.png  # Evidencias visuales reales en Google Colab
└── presentacion/Sustentacion_Ejecutiva_U5.pptx      # Presentación ejecutiva 16:9 (13 diapositivas)
```

---

## 3. Reglas Operativas Inquebrantables
- **Entorno de validación oficial**: **Google Colab** (no Databricks), acorde con el lineamiento `repo_final_big_data.png`.
- **Integridad de datos históricos**: Nunca modificar ni eliminar `U3_almacenamiento_y_pipelines/Actividad 3/Datos/` ni `Actividad 4 - Entrega final/`.
- **Calidad semántica sin inferencia**: Mantener exactamente las `20` localidades (`1..20`), conservar duplicados exactos dentro del conjunto válido documentándolos en auditoría, y preservar códigos numéricos de prioridad `1..4` como `Código N (sin equivalencia)`.
- **Gestión de memoria Spark**: Proyectar solo las columnas necesarias antes de cualquier shuffle, usar `F.broadcast()` exclusivamente en tablas dimensionales `< 1 MB`, configurar `spark.sql.shuffle.partitions` en `2–3×` núcleos, y liberar `.unpersist()` en bloque `finally:`.
