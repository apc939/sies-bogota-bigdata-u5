"""Capa Silver PySpark: proyección, validación, cuarentena JSONL, Broadcast Joins y Parquet."""
from __future__ import annotations

import json
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from src.catalogs import build_dim_localidad, build_dim_prioridad, build_dim_tipo
from src.config import (
    GOLD_DIR,
    QUARANTINE_DIR,
    SILVER_DIR,
    STAGING_DIR,
    WINDOW_END_EXCLUSIVE,
    WINDOW_START,
    YEAR1_END_EXCLUSIVE,
    YEAR1_LABEL,
    YEAR2_LABEL,
    optimal_partitions,
)
from src.exceptions import SchemaValidationError, SparkProcessingError, get_logger

logger = get_logger(__name__)

STAGING_SCHEMA = StructType(
    [
        StructField("FECHA_INICIO_DESPLAZAMIENTO_MOVIL", StringType(), True),
        StructField("CODIGO_LOCALIDAD", StringType(), True),
        StructField("TIPO_INCIDENTE", StringType(), True),
        StructField("PRIORIDAD_FINAL", StringType(), True),
        StructField("source_month", StringType(), True),
    ]
)

ACCENT_SRC = "ÁÉÍÓÚÜÑÎáéíóúüñî"
ACCENT_DST = "AEIOUUNIAEIOUUNI"


def _normalize_sql_expr(col_expr):
    """Normaliza texto en Spark SQL nativo (sin UDFs Python) para Broadcast Join."""
    cleaned = F.coalesce(F.trim(col_expr), F.lit(""))
    stripped = F.translate(cleaned, ACCENT_SRC, ACCENT_DST)
    return F.upper(F.regexp_replace(stripped, r"\s+", " "))


def run_bronze_to_silver(
    spark: SparkSession,
    staging_dir: Path | None = None,
    silver_dir: Path | None = None,
    quarantine_dir: Path | None = None,
    gold_dir: Path | None = None,
    window_start: str = WINDOW_START,
    window_end_exclusive: str = WINDOW_END_EXCLUSIVE,
    shuffle_partitions: int | None = None,
) -> dict:
    """Ejecuta limpieza, cuarentena, Broadcast Joins y particionamiento Silver Parquet."""
    staging_dir = staging_dir or STAGING_DIR
    silver_dir = silver_dir or SILVER_DIR
    quarantine_dir = quarantine_dir or QUARANTINE_DIR
    gold_dir = gold_dir or GOLD_DIR

    staging_files = sorted(staging_dir.glob("*.csv"))
    if not staging_files:
        raise SchemaValidationError(f"No hay archivos staging CSV en {staging_dir}")

    silver_out = silver_dir / "sies_silver_parquet"
    quarantine_file = quarantine_dir / "cuarentena_u5.jsonl"
    gold_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    target_parts = shuffle_partitions or optimal_partitions()

    try:
        # 1. Lectura con esquema explícito y proyección temprana de columnas
        df_raw = (
            spark.read.option("header", "true")
            .option("sep", ";")
            .option("encoding", "UTF-8")
            .schema(STAGING_SCHEMA)
            .csv([str(p) for p in staging_files])
            .select(
                "FECHA_INICIO_DESPLAZAMIENTO_MOVIL",
                "CODIGO_LOCALIDAD",
                "TIPO_INCIDENTE",
                "PRIORIDAD_FINAL",
                "source_month",
            )
        )

        # 2. Parsing robusto de fechas mixtas y validación de reglas de negocio
        raw_date = F.trim(F.col("FECHA_INICIO_DESPLAZAMIENTO_MOVIL"))
        fecha_ts = F.coalesce(
            F.to_timestamp(raw_date, "yyyy-MM-dd HH:mm:ss"),
            F.to_timestamp(raw_date, "yyyy-MM dd HH:mm:ss"),
            F.to_timestamp(raw_date, "yyyyMM-dd HH:mm:ss"),
            F.to_timestamp(raw_date, "dd/MM/yyyy HH:mm:ss"),
            F.to_timestamp(raw_date, "dd/MM/yyyy HH:mm"),
            F.to_timestamp(raw_date, "yyyy-MM-dd"),
        )
        cod_loc_num = F.regexp_extract(F.trim(F.col("CODIGO_LOCALIDAD")), r"^(\d+)$", 1)
        cod_loc = F.when(cod_loc_num != "", cod_loc_num.cast("int")).otherwise(F.lit(None).cast("int"))

        ts_start = F.to_timestamp(F.lit(window_start), "yyyy-MM-dd")
        ts_end = F.to_timestamp(F.lit(window_end_exclusive), "yyyy-MM-dd")

        motivo = (
            F.when(fecha_ts.isNull(), F.lit("fecha_invalida"))
            .when((fecha_ts < ts_start) | (fecha_ts >= ts_end), F.lit("fuera_periodo_24m"))
            .when(cod_loc.isNull() | (cod_loc < 1) | (cod_loc > 20), F.lit("localidad_invalida"))
            .otherwise(F.lit(None))
        )

        df_tagged = df_raw.withColumn("fecha_ts", fecha_ts).withColumn("codigo_localidad", cod_loc).withColumn("motivo_rechazo", motivo)

        # 3. Cuarentena exacta en JSONL
        df_quarantine = df_tagged.filter(F.col("motivo_rechazo").isNotNull())
        quarantine_rows = df_quarantine.select(
            "source_month",
            "FECHA_INICIO_DESPLAZAMIENTO_MOVIL",
            "CODIGO_LOCALIDAD",
            "TIPO_INCIDENTE",
            "PRIORIDAD_FINAL",
            "motivo_rechazo",
        ).toLocalIterator()

        q_counts = {"fecha_invalida": 0, "fuera_periodo_24m": 0, "localidad_invalida": 0}
        total_quarantine = 0
        with quarantine_file.open("w", encoding="utf-8") as q_fh:
            for row in quarantine_rows:
                rec = row.asDict()
                reason = rec["motivo_rechazo"]
                q_counts[reason] = q_counts.get(reason, 0) + 1
                q_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                total_quarantine += 1

        # 4. Registros válidos + claves normalizadas para Broadcast Joins
        df_valid = df_tagged.filter(F.col("motivo_rechazo").isNull()).drop("motivo_rechazo")

        tipo_norm = _normalize_sql_expr(F.col("TIPO_INCIDENTE"))
        tipo_clave = (
            F.when(tipo_norm == "", F.lit("SIN_D"))
            .when(tipo_norm.startswith("ACOMPA"), F.lit("ACOMPANAMIENTO A EVENTO"))
            .when(tipo_norm.contains(" - "), F.trim(F.split(tipo_norm, " - ", 2).getItem(0)))
            .otherwise(tipo_norm)
        )
        prio_norm = _normalize_sql_expr(F.col("PRIORIDAD_FINAL"))
        prio_clave = F.when(prio_norm == "", F.lit("SIN_D")).otherwise(prio_norm)

        df_keyed = df_valid.withColumn("tipo_clave_norm", tipo_clave).withColumn("prioridad_clave_norm", prio_clave)

        # 5. Broadcast Joins explícitos con catálogos pequeños (<1 MB)
        dim_loc = build_dim_localidad(spark)
        dim_tipo = build_dim_tipo(spark)
        dim_prio = build_dim_prioridad(spark)

        df_joined = (
            df_keyed.join(F.broadcast(dim_loc), on="codigo_localidad", how="inner")
            .join(F.broadcast(dim_tipo), on="tipo_clave_norm", how="left")
            .join(F.broadcast(dim_prio), on="prioridad_clave_norm", how="left")
        )

        # Fallback limpio sin perder datos si aparece una categoría nueva
        df_enriched = (
            df_joined.withColumn(
                "tipo",
                F.coalesce(
                    F.col("tipo"),
                    F.when(F.trim(F.col("TIPO_INCIDENTE")) != "", F.initcap(F.trim(F.col("TIPO_INCIDENTE")))).otherwise(
                        F.lit("Sin dato")
                    ),
                ),
            )
            .withColumn(
                "prioridad",
                F.coalesce(
                    F.col("prioridad"),
                    F.when(F.trim(F.col("PRIORIDAD_FINAL")) != "", F.trim(F.col("PRIORIDAD_FINAL"))).otherwise(
                        F.lit("Sin dato")
                    ),
                ),
            )
            .withColumn("fecha_dia", F.to_date(F.col("fecha_ts")))
            .withColumn("anio", F.year(F.col("fecha_ts")))
            .withColumn("mes", F.month(F.col("fecha_ts")))
            .withColumn("anio_mes", F.date_format(F.col("fecha_ts"), "yyyy-MM"))
            .withColumn(
                "ciclo_anual",
                F.when(
                    F.col("fecha_ts") < F.to_timestamp(F.lit(YEAR1_END_EXCLUSIVE), "yyyy-MM-dd"),
                    F.lit(YEAR1_LABEL),
                ).otherwise(F.lit(YEAR2_LABEL)),
            )
            # Spark dayofweek: 1=Dom..7=Sáb -> ISO/Pandas 0=Lun..6=Dom
            .withColumn("dia_semana", (F.dayofweek(F.col("fecha_ts")) + F.lit(5)) % F.lit(7))
            .withColumn("hora", F.hour(F.col("fecha_ts")))
            .select(
                "fecha_ts",
                "fecha_dia",
                "anio",
                "mes",
                "anio_mes",
                "ciclo_anual",
                "dia_semana",
                "hora",
                "codigo_localidad",
                "localidad",
                "tipo",
                "prioridad",
                "source_month",
            )
        )

        # Capturar evidencia del plan físico (BroadcastHashJoin)
        physical_plan = df_enriched._jdf.queryExecution().simpleString()
        plan_path = gold_dir / "spark_physical_plan.txt"
        plan_path.write_text(physical_plan, encoding="utf-8")
        if "BroadcastHashJoin" not in physical_plan:
            raise SparkProcessingError(
                "No se detectó BroadcastHashJoin en el plan físico de Spark."
            )

        # 6. Particionamiento óptimo (2-3x núcleos) y escritura Parquet Snappy particionada
        df_enriched.repartition(target_parts, "anio", "mes").write.mode("overwrite").partitionBy(
            "anio", "mes"
        ).parquet(str(silver_out))

        # 7. Auditoría de conservación sobre Silver escrito
        df_silver_check = spark.read.parquet(str(silver_out))
        valid_count = df_silver_check.count()
        raw_count = df_raw.count()

        if raw_count != valid_count + total_quarantine:
            raise SchemaValidationError(
                f"Violación de conservación de filas: entrada={raw_count}, "
                f"validas={valid_count}, cuarentena={total_quarantine}"
            )

        distinct_valid = df_silver_check.select(
            "fecha_ts", "codigo_localidad", "tipo", "prioridad"
        ).distinct().count()
        exact_duplicates_preserved = valid_count - distinct_valid

        unmapped_types = [
            r["tipo"]
            for r in df_silver_check.filter(~F.col("tipo").isin(list(set(build_dim_tipo(spark).toPandas()["tipo"]))))
            .select("tipo")
            .distinct()
            .collect()
        ]

        audit = {
            "filas_entrada": int(raw_count),
            "filas_validas": int(valid_count),
            "filas_cuarentena": int(total_quarantine),
            "cuarentena_por_motivo": q_counts,
            "duplicados_exactos_validos_conservados": int(exact_duplicates_preserved),
            "conservacion_verificada": True,
            "broadcast_hash_join_verificado": True,
            "shuffle_partitions_usado": int(target_parts),
            "particiones_fisicas_anio_mes": len(list(silver_out.glob("anio=*/mes=*"))),
            "tipos_fuera_catalogo_base": unmapped_types,
            "silver_path": str(silver_out),
            "quarantine_path": str(quarantine_file),
            "physical_plan_path": str(plan_path),
        }
        (gold_dir / "auditoria_calidad_24m.json").write_text(
            json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(
            "Silver completado | entrada=%s | validas=%s | cuarentena=%s | particiones=%s",
            f"{raw_count:,}",
            f"{valid_count:,}",
            f"{total_quarantine:,}",
            audit["particiones_fisicas_anio_mes"],
        )
        return audit
    except SchemaValidationError:
        raise
    except Exception as exc:
        raise SparkProcessingError(f"Fallo en capa Silver PySpark: {exc}") from exc
