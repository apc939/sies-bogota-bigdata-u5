"""Capa Gold PySpark: caché selectiva (.persist/.unpersist), cubos analíticos, YoY y hallazgos 24M."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.config import (
    GOLD_DIR,
    GOLD_PARQUET_DIR,
    SILVER_DIR,
    WINDOW_END_EXCLUSIVE,
    WINDOW_START,
    YEAR1_LABEL,
    YEAR2_LABEL,
)
from src.exceptions import SparkProcessingError, get_logger

logger = get_logger(__name__)

WEEKDAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
REL_MONTH_NAMES = [
    (1, "Nov"),
    (2, "Dic"),
    (3, "Ene"),
    (4, "Feb"),
    (5, "Mar"),
    (6, "Abr"),
    (7, "May"),
    (8, "Jun"),
    (9, "Jul"),
    (10, "Ago"),
    (11, "Sep"),
    (12, "Oct"),
]


def _calendar_days(start_str: str, end_exclusive_str: str) -> list[str]:
    start_d = date.fromisoformat(start_str)
    end_d = date.fromisoformat(end_exclusive_str)
    days = []
    cur = start_d
    while cur < end_d:
        days.append(cur.isoformat())
        cur += timedelta(days=1)
    return days


def run_silver_to_gold(
    spark: SparkSession,
    silver_dir: Path | None = None,
    gold_dir: Path | None = None,
    gold_parquet_dir: Path | None = None,
    window_start: str = WINDOW_START,
    window_end_exclusive: str = WINDOW_END_EXCLUSIVE,
) -> dict:
    """Materializa cubos Gold en Parquet + JSON compacto y calcula hallazgos interanuales."""
    silver_dir = silver_dir or SILVER_DIR
    gold_dir = gold_dir or GOLD_DIR
    gold_parquet_dir = gold_parquet_dir or GOLD_PARQUET_DIR
    silver_path = silver_dir / "sies_silver_parquet"

    if not silver_path.exists():
        raise SparkProcessingError(f"No existe capa Silver en {silver_path}")

    gold_dir.mkdir(parents=True, exist_ok=True)
    gold_parquet_dir.mkdir(parents=True, exist_ok=True)

    # Proyección estricta de columnas analíticas necesarias
    df_silver = (
        spark.read.parquet(str(silver_path))
        .select(
            "fecha_dia",
            "anio_mes",
            "ciclo_anual",
            "dia_semana",
            "hora",
            "localidad",
            "tipo",
            "prioridad",
        )
        .persist(StorageLevel.MEMORY_AND_DISK)
    )

    try:
        total_valid = df_silver.count()
        if total_valid == 0:
            raise SparkProcessingError("La capa Silver contiene 0 registros válidos.")

        # 1. Gold Diario
        df_gold_diario = df_silver.groupBy("fecha_dia", "anio_mes", "ciclo_anual", "dia_semana").agg(
            F.count("*").alias("registros")
        )
        df_gold_diario.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_diario.parquet"))

        # 2. Gold Calor Día-Hora
        df_gold_calor = df_silver.groupBy("ciclo_anual", "dia_semana", "hora").agg(
            F.count("*").alias("registros")
        )
        df_gold_calor.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_calor.parquet"))

        # 3. Gold Localidades
        df_gold_loc = df_silver.groupBy("localidad", "ciclo_anual").agg(F.count("*").alias("registros"))
        df_gold_loc.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_localidades.parquet"))

        # 4. Gold Tipos
        df_gold_tipos = df_silver.groupBy("tipo", "ciclo_anual").agg(F.count("*").alias("registros"))
        df_gold_tipos.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_tipos.parquet"))

        # 5. Gold Prioridades Mensuales
        df_gold_prio = df_silver.groupBy("anio_mes", "prioridad").agg(F.count("*").alias("registros"))
        df_gold_prio.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_prioridades_mensual.parquet"))

        # 6. Cubo Interactivo Diario (fecha_dia, localidad, tipo, prioridad -> registros)
        df_cube_daily = df_silver.groupBy("fecha_dia", "localidad", "tipo", "prioridad").agg(
            F.count("*").alias("registros")
        )
        df_cube_daily.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_cubo_diario.parquet"))

        # 7. Cubo Mensual x Hora (anio_mes, dia_semana, hora, localidad, tipo, prioridad -> registros)
        df_cube_hour = df_silver.groupBy(
            "anio_mes", "dia_semana", "hora", "localidad", "tipo", "prioridad"
        ).agg(F.count("*").alias("registros"))
        df_cube_hour.write.mode("overwrite").parquet(str(gold_parquet_dir / "gold_cubo_horario.parquet"))

        # Recolectar cubos pre-agregados (pequeños) a Python para serialización exacta del dashboard
        pdf_daily = df_cube_daily.toPandas()
        pdf_hour = df_cube_hour.toPandas()

        pdf_daily["fecha_str"] = pd.to_datetime(pdf_daily["fecha_dia"]).dt.strftime("%Y-%m-%d")
        all_days = _calendar_days(window_start, window_end_exclusive)
        # Si es un fixture pequeño con fechas específicas fuera del rango estándar, usar rango observado
        observed_min = pdf_daily["fecha_str"].min()
        observed_max = pdf_daily["fecha_str"].max()
        if observed_min >= window_start and observed_max < window_end_exclusive:
            calendar_days = all_days
        else:
            calendar_days = _calendar_days(
                observed_min,
                (date.fromisoformat(observed_max) + timedelta(days=1)).isoformat(),
            )

        localidades = sorted(pdf_daily["localidad"].unique().tolist())
        tipos = sorted(pdf_daily["tipo"].unique().tolist())
        prioridades = sorted(pdf_daily["prioridad"].unique().tolist())
        meses = sorted({d[:7] for d in calendar_days})

        day_idx = {d: i for i, d in enumerate(calendar_days)}
        loc_idx = {v: i for i, v in enumerate(localidades)}
        tipo_idx = {v: i for i, v in enumerate(tipos)}
        prio_idx = {v: i for i, v in enumerate(prioridades)}
        mes_idx = {m: i for i, m in enumerate(meses)}

        daily_records = [
            [
                day_idx[r.fecha_str],
                loc_idx[r.localidad],
                tipo_idx[r.tipo],
                prio_idx[r.prioridad],
                int(r.registros),
            ]
            for r in pdf_daily.itertuples(index=False)
            if r.fecha_str in day_idx
        ]

        # Cubo horario agrupado por (anio_mes, dia_semana, hora, localidad, tipo, prioridad)
        # para garantizar filtrado horario exacto sin cargar filas crudas en el navegador
        hour_records = [
            [
                mes_idx[r.anio_mes],
                int(r.dia_semana),
                int(r.hora),
                loc_idx[r.localidad],
                tipo_idx[r.tipo],
                prio_idx[r.prioridad],
                int(r.registros),
            ]
            for r in pdf_hour.itertuples(index=False)
            if r.anio_mes in mes_idx
        ]

        cube_payload = {
            "meta": {
                "window_start": calendar_days[0],
                "window_end": calendar_days[-1],
                "calendar_days": len(calendar_days),
                "total_registros": int(total_valid),
                "year1_label": YEAR1_LABEL,
                "year2_label": YEAR2_LABEL,
                "source": "PySpark Gold Pre-Aggregated Cube (Silver Parquet -> .persist() -> Gold)",
            },
            "dims": {
                "fechas": calendar_days,
                "meses": meses,
                "localidades": localidades,
                "tipos": tipos,
                "prioridades": prioridades,
            },
            "daily_cube": daily_records,
            "hourly_cube": hour_records,
        }
        cube_path = gold_dir / "dashboard_cube.json"
        cube_path.write_text(
            json.dumps(cube_payload, separators=(",", ":"), ensure_ascii=False),
            encoding="utf-8",
        )

        # Calcular hallazgos cuantitativos 24M + YoY dinámicamente desde Spark
        hallazgos = _compute_insights_24m(df_silver, calendar_days, total_valid)
        hallazgos_path = gold_dir / "hallazgos_24m.json"
        hallazgos_path.write_text(json.dumps(hallazgos, indent=2, ensure_ascii=False), encoding="utf-8")

        summary = {
            "total_registros_gold": int(total_valid),
            "dias_calendario": len(calendar_days),
            "meses_cubiertos": len(meses),
            "filas_cubo_diario": len(daily_records),
            "filas_cubo_horario": len(hour_records),
            "dashboard_cube_bytes": cube_path.stat().st_size,
            "cube_path": str(cube_path),
            "hallazgos_path": str(hallazgos_path),
            "cache_unpersisted": True,
        }
        logger.info(
            "Gold completado | registros=%s | cube_daily=%s | cube_hourly=%s | json=%.2f MiB",
            f"{total_valid:,}",
            f"{len(daily_records):,}",
            f"{len(hour_records):,}",
            cube_path.stat().st_size / (1024 * 1024),
        )
        return summary
    except Exception as exc:
        raise SparkProcessingError(f"Fallo en capa Gold PySpark: {exc}") from exc
    finally:
        # Liberación explícita de caché selectiva
        df_silver.unpersist()


def _compute_insights_24m(df_silver, calendar_days: list[str], total_valid: int) -> dict:
    """Calcula dinámicamente métricas e insights de los 24 meses + comparación interanual YoY."""
    cal_df = pd.DataFrame({"fecha_str": calendar_days})
    cal_df["fecha_dt"] = pd.to_datetime(cal_df["fecha_str"])
    cal_df["anio_mes"] = cal_df["fecha_dt"].dt.strftime("%Y-%m")
    cal_df["dia_semana"] = cal_df["fecha_dt"].dt.day_of_week

    # 1. Horas
    horas_pd = (
        df_silver.groupBy("hora").agg(F.count("*").alias("registros")).orderBy("hora").toPandas()
    )
    horas_full = pd.DataFrame({"hora": range(24)}).merge(horas_pd, on="hora", how="left").fillna(0)
    horas_full["registros"] = horas_full["registros"].astype(int)
    peak_hour_row = horas_full.sort_values("registros", ascending=False).iloc[0]
    valley_hour_row = horas_full.sort_values("registros", ascending=True).iloc[0]

    # 2. Diario y días de semana
    daily_pd = (
        df_silver.groupBy("fecha_dia").agg(F.count("*").alias("registros")).toPandas()
    )
    daily_pd["fecha_str"] = pd.to_datetime(daily_pd["fecha_dia"]).dt.strftime("%Y-%m-%d")
    daily_full = cal_df.merge(daily_pd[["fecha_str", "registros"]], on="fecha_str", how="left").fillna(0)
    daily_full["registros"] = daily_full["registros"].astype(int)

    wd_stats = (
        daily_full.groupby("dia_semana")["registros"]
        .agg(["sum", "count", "mean", "median", "std", lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)])
        .reset_index()
    )
    wd_stats.columns = ["dia_semana", "sum", "dias", "mean", "median", "std", "q25", "q75"]
    wd_top = wd_stats.sort_values("mean", ascending=False).iloc[0]
    wd_low = wd_stats.sort_values("mean", ascending=True).iloc[0]

    # 3. Mensual y YoY (Año 1 vs Año 2)
    monthly_full = (
        daily_full.groupby("anio_mes")["registros"].agg(["sum", "count", "mean"]).reset_index()
    )
    monthly_full.columns = ["anio_mes", "registros", "dias", "promedio_diario"]
    month_max = monthly_full.sort_values("promedio_diario", ascending=False).iloc[0]
    month_min = monthly_full.sort_values("promedio_diario", ascending=True).iloc[0]

    ciclo_pd = (
        df_silver.groupBy("ciclo_anual").agg(F.count("*").alias("registros")).toPandas()
    )
    ciclo_map = {r["ciclo_anual"]: int(r["registros"]) for _, r in ciclo_pd.iterrows()}
    y1_total = ciclo_map.get(YEAR1_LABEL, 0)
    y2_total = ciclo_map.get(YEAR2_LABEL, 0)
    yoy_pct = ((y2_total - y1_total) / y1_total * 100.0) if y1_total else 0.0

    # Comparativo mensual alineado (Nov..Oct)
    yoy_rows = []
    for rel_idx, label in REL_MONTH_NAMES:
        m_num = ((10 + rel_idx - 1) % 12) + 1
        y1_ym = f"{2024 if m_num >= 11 else 2025}-{m_num:02d}"
        y2_ym = f"{2025 if m_num >= 11 else 2026}-{m_num:02d}"
        r1 = monthly_full.loc[monthly_full["anio_mes"] == y1_ym]
        r2 = monthly_full.loc[monthly_full["anio_mes"] == y2_ym]
        v1 = int(r1["registros"].iloc[0]) if len(r1) else 0
        v2 = int(r2["registros"].iloc[0]) if len(r2) else 0
        avg1 = float(r1["promedio_diario"].iloc[0]) if len(r1) else 0.0
        avg2 = float(r2["promedio_diario"].iloc[0]) if len(r2) else 0.0
        delta = ((avg2 - avg1) / avg1 * 100.0) if avg1 else 0.0
        yoy_rows.append(
            {
                "orden": rel_idx,
                "mes_corto": label,
                "ym_y1": y1_ym,
                "ym_y2": y2_ym,
                "registros_y1": v1,
                "registros_y2": v2,
                "promedio_y1": round(avg1, 2),
                "promedio_y2": round(avg2, 2),
                "variacion_pct": round(delta, 2),
            }
        )

    # 4. Localidades
    loc_pd = (
        df_silver.groupBy("localidad")
        .agg(F.count("*").alias("registros"))
        .orderBy(F.desc("registros"))
        .toPandas()
    )
    top3_locs = loc_pd.head(3).to_dict(orient="records")
    top3_share = float(loc_pd.head(3)["registros"].sum()) / total_valid * 100.0 if total_valid else 0.0

    # 5. Tipos y cruce Kennedy Heridos 07-09h
    tipo_pd = (
        df_silver.groupBy("tipo")
        .agg(F.count("*").alias("registros"))
        .orderBy(F.desc("registros"))
        .toPandas()
    )
    top_tipo = tipo_pd.iloc[0]
    kennedy_heridos_total = df_silver.filter(
        (F.col("localidad") == "Kennedy") & (F.col("tipo") == "Heridos accidentales")
    ).count()
    kennedy_heridos_07_09 = df_silver.filter(
        (F.col("localidad") == "Kennedy")
        & (F.col("tipo") == "Heridos accidentales")
        & (F.col("hora").between(7, 9))
    ).count()

    # 6. Prioridades
    prio_pd = (
        df_silver.groupBy("prioridad")
        .agg(F.count("*").alias("registros"))
        .orderBy(F.desc("registros"))
        .toPandas()
    )

    return {
        "total_registros": int(total_valid),
        "dias_calendario": len(calendar_days),
        "promedio_diario_global": round(total_valid / len(calendar_days), 2),
        "pico_horario": {
            "hora_pico": int(peak_hour_row["hora"]),
            "registros_pico": int(peak_hour_row["registros"]),
            "pct_total": round(float(peak_hour_row["registros"]) / total_valid * 100.0, 2),
            "hora_valle": int(valley_hour_row["hora"]),
            "registros_valle": int(valley_hour_row["registros"]),
            "razon_pico_valle": round(
                float(peak_hour_row["registros"]) / max(1, float(valley_hour_row["registros"])), 2
            ),
        },
        "dia_semana": {
            "mayor_promedio": {
                "dia": WEEKDAY_NAMES[int(wd_top["dia_semana"])],
                "promedio": round(float(wd_top["mean"]), 2),
                "mediana": round(float(wd_top["median"]), 1),
                "registros": int(wd_top["sum"]),
                "dias": int(wd_top["dias"]),
            },
            "menor_promedio": {
                "dia": WEEKDAY_NAMES[int(wd_low["dia_semana"])],
                "promedio": round(float(wd_low["mean"]), 2),
                "mediana": round(float(wd_low["median"]), 1),
                "registros": int(wd_low["sum"]),
                "dias": int(wd_low["dias"]),
            },
        },
        "mensual_yoy": {
            "mes_mayor_promedio": {
                "anio_mes": str(month_max["anio_mes"]),
                "promedio_diario": round(float(month_max["promedio_diario"]), 2),
                "registros": int(month_max["registros"]),
            },
            "mes_menor_promedio": {
                "anio_mes": str(month_min["anio_mes"]),
                "promedio_diario": round(float(month_min["promedio_diario"]), 2),
                "registros": int(month_min["registros"]),
            },
            "registros_anio_1": y1_total,
            "registros_anio_2": y2_total,
            "variacion_yoy_pct": round(yoy_pct, 2),
            "comparativo_mensual": yoy_rows,
        },
        "territorial": {
            "top3": [
                {
                    "localidad": r["localidad"],
                    "registros": int(r["registros"]),
                    "pct": round(int(r["registros"]) / total_valid * 100.0, 2),
                }
                for r in top3_locs
            ],
            "top3_share_pct": round(top3_share, 2),
            "top10": [
                {
                    "localidad": r["localidad"],
                    "registros": int(r["registros"]),
                    "pct": round(int(r["registros"]) / total_valid * 100.0, 2),
                }
                for r in loc_pd.head(10).to_dict(orient="records")
            ],
        },
        "incidentes": {
            "total_categorias": int(len(tipo_pd)),
            "principal": {
                "tipo": str(top_tipo["tipo"]),
                "registros": int(top_tipo["registros"]),
                "pct": round(int(top_tipo["registros"]) / total_valid * 100.0, 2),
            },
            "top5": [
                {
                    "tipo": r["tipo"],
                    "registros": int(r["registros"]),
                    "pct": round(int(r["registros"]) / total_valid * 100.0, 2),
                }
                for r in tipo_pd.head(5).to_dict(orient="records")
            ],
            "kennedy_heridos_total": int(kennedy_heridos_total),
            "kennedy_heridos_07_09": int(kennedy_heridos_07_09),
            "kennedy_heridos_07_09_pct": round(
                kennedy_heridos_07_09 / max(1, kennedy_heridos_total) * 100.0, 2
            ),
        },
        "prioridades": [
            {
                "prioridad": r["prioridad"],
                "registros": int(r["registros"]),
                "pct": round(int(r["registros"]) / total_valid * 100.0, 2),
            }
            for r in prio_pd.to_dict(orient="records")
        ],
    }
