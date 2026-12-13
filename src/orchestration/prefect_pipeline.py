"""Orquestador End-to-End con Prefect 3 (@flow / @task) compatible con Colab y Local."""
from __future__ import annotations

import os
from dataclasses import asdict
from pathlib import Path

# Modo efímero local por defecto para ejecución limpia sin servidor Prefect externo
os.environ.setdefault("PREFECT_LOGGING_TO_API_ENABLED", "false")
os.environ.setdefault("PREFECT_SERVER_ALLOW_EPHEMERAL_MODE", "true")
# Asegurar que el servidor efímero local (127.0.0.1) no pase por proxies HTTP locales
_existing_no_proxy = os.environ.get("NO_PROXY", os.environ.get("no_proxy", ""))
_no_proxy_parts = [p.strip() for p in _existing_no_proxy.split(",") if p.strip()]
for _host in ("127.0.0.1", "localhost"):
    if _host not in _no_proxy_parts:
        _no_proxy_parts.append(_host)
os.environ["NO_PROXY"] = ",".join(_no_proxy_parts)
os.environ["no_proxy"] = os.environ["NO_PROXY"]

from prefect import flow, task

from src.benchmarks.engine_benchmark import run_benchmarks_and_scalability
from src.config import GOLD_DIR, RAW_DIR, SILVER_DIR, STAGING_DIR, ensure_directories
from src.exceptions import get_logger
from src.ingestion.ckan_ingestor import ingest_24_months
from src.spark_pipeline.bronze_to_silver import run_bronze_to_silver
from src.spark_pipeline.session import build_spark_session
from src.spark_pipeline.silver_to_gold import run_silver_to_gold

logger = get_logger(__name__)


@task(name="ingest-24m-ckan", retries=2, retry_delay_seconds=3)
def task_ingest_24m(allow_network: bool = True) -> dict:
    """Ingesta y armonización de schema drift para los 24 meses reales."""
    records = ingest_24_months(
        raw_dir=RAW_DIR,
        staging_dir=STAGING_DIR,
        gold_dir=GOLD_DIR,
        allow_network=allow_network,
    )
    return {
        "months": len(records),
        "raw_rows": sum(r.raw_rows for r in records),
        "files": [asdict(r) for r in records],
    }


@task(name="curate-silver-pyspark", retries=1, retry_delay_seconds=2)
def task_curate_silver_spark() -> dict:
    """Ejecuta capa Silver en PySpark (proyección, Broadcast Joins, cuarentena, Parquet)."""
    spark = build_spark_session()
    return run_bronze_to_silver(spark, staging_dir=STAGING_DIR, silver_dir=SILVER_DIR, gold_dir=GOLD_DIR)


@task(name="build-gold-cubes", retries=1, retry_delay_seconds=2)
def task_build_gold_cubes() -> dict:
    """Materializa cubos Gold en PySpark con caché selectiva y cálculo YoY."""
    spark = build_spark_session()
    return run_silver_to_gold(spark, silver_dir=SILVER_DIR, gold_dir=GOLD_DIR)


@task(name="run-benchmarks-and-scale", retries=1, retry_delay_seconds=2)
def task_run_benchmarks(repetitions: int = 5) -> dict:
    """Ejecuta benchmark de 5 motores y prueba de escalabilidad 1x-8x."""
    spark = build_spark_session()
    return run_benchmarks_and_scalability(spark, repetitions=repetitions)


@task(name="export-executive-dashboard", retries=1, retry_delay_seconds=2)
def task_export_dashboard() -> dict:
    """Exporta las 7 figuras PNG de cubos Gold y el Dashboard Ejecutivo HTML interactivo."""
    from src.visualization.charts import export_gold_figures
    from src.visualization.html_dashboard import build_executive_dashboard_html

    fig_paths = export_gold_figures()
    html_path = build_executive_dashboard_html()
    return {
        "figures_count": len(fig_paths),
        "dashboard_html": str(html_path),
    }


@task(name="generate-report-slides-script", retries=1, retry_delay_seconds=2)
def task_generate_docs() -> dict:
    """Genera Reporte Técnico PDF, Presentación PPTX, Guion de Video y Notebook Colab."""
    from src.reporting.notebook_builder import build_colab_notebook
    from src.reporting.presentation_builder import build_executive_presentation
    from src.reporting.readme_builder import build_readme
    from src.reporting.technical_report import build_technical_report_pdf
    from src.reporting.video_script import build_video_script

    pdf_path = build_technical_report_pdf()
    pptx_path = build_executive_presentation()
    script_path = build_video_script()
    nb_path = build_colab_notebook()
    readme_path = build_readme()
    return {
        "pdf": str(pdf_path),
        "pptx": str(pptx_path),
        "video_script": str(script_path),
        "notebook": str(nb_path),
        "readme": str(readme_path),
    }


@flow(name="sies-bogota-end-to-end-u5", log_prints=True)
def run_sies_pipeline(
    allow_network: bool = True,
    run_benchmarks: bool = True,
    generate_docs: bool = True,
    benchmark_repetitions: int = 5,
) -> dict:
    """Pipeline maestro End-to-End SIES 123 Bogotá (Unidad 5)."""
    ensure_directories()
    logger.info("Iniciando flujo Prefect 3: sies-bogota-end-to-end-u5")

    ingest_res = task_ingest_24m(allow_network=allow_network)
    silver_res = task_curate_silver_spark()
    gold_res = task_build_gold_cubes()

    bench_res = None
    if run_benchmarks:
        bench_res = task_run_benchmarks(repetitions=benchmark_repetitions)

    dash_res = task_export_dashboard()

    docs_res = None
    if generate_docs:
        docs_res = task_generate_docs()

    return {
        "ingest": {"months": ingest_res["months"], "raw_rows": ingest_res["raw_rows"]},
        "silver": silver_res,
        "gold": gold_res,
        "benchmarks": {
            "speedup_opt_vs_naive": bench_res["speedup_spark_opt_vs_naive"] if bench_res else None,
            "total_rows_24m": bench_res["total_rows_24m"] if bench_res else None,
        },
        "dashboard": dash_res,
        "docs": docs_res,
    }


if __name__ == "__main__":
    summary = run_sies_pipeline()
    print("Pipeline U5 finalizado:", summary)
