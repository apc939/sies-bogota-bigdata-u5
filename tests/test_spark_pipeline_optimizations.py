"""Pruebas TDD de optimizaciones PySpark (BroadcastHashJoin, particiones, conservación y equivalencia)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import polars as pl

from src.config import detect_cpu_cores, optimal_partitions
from src.ingestion.ckan_ingestor import harmonize_csv_to_staging
from src.spark_pipeline.bronze_to_silver import run_bronze_to_silver
from src.spark_pipeline.silver_to_gold import run_silver_to_gold


def test_optimal_partitions_rule_2x_to_3x_cores():
    cores = detect_cpu_cores()
    parts = optimal_partitions(cores)
    assert parts >= 4
    assert parts <= 24
    if 2 <= cores <= 12:
        assert 2 * cores <= parts <= 3 * cores


def test_bronze_to_silver_broadcast_join_quarantine_and_equivalence(spark_session, tmp_path: Path):
    raw_dir = tmp_path / "raw"
    staging_dir = tmp_path / "staging"
    silver_dir = tmp_path / "silver"
    quarantine_dir = tmp_path / "quarantine"
    gold_dir = tmp_path / "gold"
    raw_dir.mkdir()

    # 6 filas entrada: 4 válidas (incluyendo 1 duplicado exacto + código prioridad 2) y 2 inválidas
    csv_1 = raw_dir / "SIES_2024-11.csv"
    csv_1.write_text(
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;TIPO_INCIDENTE;PRIORIDAD FINAL\n"
        "2024-11-01 10:00:00;8;HERIDO - HERIDOS ACCIDENTALES;Alta\n"
        "2024-11-01 10:00:00;8;HERIDO - HERIDOS ACCIDENTALES;Alta\n"
        "15/11/2024 14:30;11;Acompañamiento Evento;2\n"
        "fecha_mala;8;ENFERMO;Media\n",
        encoding="utf-8",
    )
    csv_2 = raw_dir / "SIES_2025-12.csv"
    csv_2.write_text(
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;TIPO_INCIDENTE;PRIORIDAD_FINAL\n"
        "2025-12-05 09:15:00;10;EVERES - EVENTO RESPIRATORIO;Critica\n"
        "2025-07 01 00:05:50;10;CONVULSIîN - CONVULSIîN;Alto\n"
        "202508-01 05:01:11;8;Inconsciente / Paro cardiorespiratorio;Bajo\n"
        "2025-12-05 11:00:00;99;ENFERMO;Baja\n",
        encoding="utf-8",
    )

    harmonize_csv_to_staging(csv_1, staging_dir / "SIES_2024-11.csv", "2024-11")
    harmonize_csv_to_staging(csv_2, staging_dir / "SIES_2025-12.csv", "2025-12")

    audit = run_bronze_to_silver(
        spark_session,
        staging_dir=staging_dir,
        silver_dir=silver_dir,
        quarantine_dir=quarantine_dir,
        gold_dir=gold_dir,
        shuffle_partitions=4,
    )

    assert audit["filas_entrada"] == 8
    assert audit["filas_validas"] == 6
    assert audit["filas_cuarentena"] == 2
    assert audit["conservacion_verificada"] is True
    assert audit["duplicados_exactos_validos_conservados"] == 1
    assert audit["particiones_fisicas_anio_mes"] == 4
    assert audit["broadcast_hash_join_verificado"] is True
    assert audit["tipos_fuera_catalogo_base"] == []

    plan_text = Path(audit["physical_plan_path"]).read_text(encoding="utf-8")
    assert "BroadcastHashJoin" in plan_text

    q_lines = Path(audit["quarantine_path"]).read_text(encoding="utf-8").strip().splitlines()
    assert len(q_lines) == 2

    # Verificar preservación de código 2 sin inferir y nombres canónicos
    silver_pd = pd.read_parquet(audit["silver_path"])
    assert "Código 2 (sin equivalencia)" in set(silver_pd["prioridad"])
    assert "Acompañamiento a evento" in set(silver_pd["tipo"])
    assert set(silver_pd["localidad"]) == {"Kennedy", "Suba", "Engativá"}

    # Verificar equivalencia Spark vs Polars
    silver_spark = spark_session.read.parquet(audit["silver_path"]).groupBy("localidad").count().toPandas()
    silver_polars = (
        pl.scan_parquet(str(Path(audit["silver_path"]) / "**" / "*.parquet"))
        .group_by("localidad")
        .len()
        .collect()
        .to_pandas()
    )
    merged = silver_spark.merge(silver_polars, on="localidad")
    assert (merged["count"] == merged["len"]).all()

    # Verificar Silver -> Gold (.persist() / .unpersist() y cubo JSON)
    gold_summary = run_silver_to_gold(spark_session, silver_dir=silver_dir, gold_dir=gold_dir, gold_parquet_dir=gold_dir / "parquet")
    assert gold_summary["total_registros_gold"] == 6
    assert gold_summary["cache_unpersisted"] is True
    cube = json.loads(Path(gold_summary["cube_path"]).read_text(encoding="utf-8"))
    assert sum(r[-1] for r in cube["daily_cube"]) == 6
    assert sum(r[-1] for r in cube["hourly_cube"]) == 6
