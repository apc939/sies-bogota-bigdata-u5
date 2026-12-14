"""Benchmarks comparativos (PySpark Opt/Naive, Polars, Pandas, SQLite) y escalabilidad 1x-8x."""
from __future__ import annotations

import json
import sqlite3
import statistics
import tempfile
import time
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import polars as pl
import psutil
from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.catalogs import build_dim_localidad, build_dim_prioridad, build_dim_tipo
from src.config import FIGURAS_DIR, GOLD_DIR, SILVER_DIR, STAGING_DIR, optimal_partitions
from src.exceptions import SparkProcessingError, get_logger

logger = get_logger(__name__)

# Referencias históricas consolidadas de U2 (trimestre 27,434 filas) y U3 (12 meses 115,676 filas)
HISTORICAL_BENCHMARKS = {
    "U2_3M": {
        "rows": 27434,
        "pandas_total_s": 0.323,
        "polars_total_s": 0.093,
    },
    "U3_12M": {
        "rows": 115676,
        "q1_csv_pandas_s": 0.155,
        "q1_sqlite_s": 0.168,
        "q1_parquet_pyspark_s": 0.515,
        "q2_csv_pandas_s": 0.173,
        "q2_sqlite_s": 0.143,
        "q2_parquet_pyspark_s": 0.356,
        "q3_csv_pandas_s": 0.162,
        "q3_sqlite_s": 0.158,
        "q3_parquet_pyspark_s": 0.694,
    },
}


def _rss_mib() -> float:
    proc = psutil.Process()
    rss = proc.memory_info().rss
    for child in proc.children(recursive=True):
        try:
            rss += child.memory_info().rss
        except psutil.Error:
            pass
    return round(rss / (1024 * 1024), 2)


def _time_repetitions(fn, repetitions: int = 5, warmup: bool = True) -> dict:
    if warmup:
        fn()
    times = []
    rss_peaks = []
    last_res = None
    for _ in range(repetitions):
        t0 = time.perf_counter()
        last_res = fn()
        elapsed = time.perf_counter() - t0
        times.append(elapsed)
        rss_peaks.append(_rss_mib())
    return {
        "mean_s": round(statistics.mean(times), 4),
        "std_s": round(statistics.stdev(times), 4) if len(times) > 1 else 0.0,
        "min_s": round(min(times), 4),
        "max_s": round(max(times), 4),
        "rss_peak_mib": round(max(rss_peaks), 2),
        "result": last_res,
    }


def run_benchmarks_and_scalability(
    spark: SparkSession,
    silver_dir: Path | None = None,
    staging_dir: Path | None = None,
    gold_dir: Path | None = None,
    figuras_dir: Path | None = None,
    repetitions: int = 5,
    scale_factors: tuple[int, ...] = (1, 2, 4, 8),
) -> dict:
    """Ejecuta benchmark equitativo de 5 motores en 24M y ensayo de escalabilidad 1x-8x."""
    silver_dir = silver_dir or SILVER_DIR
    staging_dir = staging_dir or STAGING_DIR
    gold_dir = gold_dir or GOLD_DIR
    figuras_dir = figuras_dir or FIGURAS_DIR

    silver_path = silver_dir / "sies_silver_parquet"
    if not silver_path.exists():
        raise SparkProcessingError(f"No existe capa Silver en {silver_path}")

    gold_dir.mkdir(parents=True, exist_ok=True)
    figuras_dir.mkdir(parents=True, exist_ok=True)

    # Preparar copia CSV consolidada temporal de Silver para comparar lectura CSV vs Parquet equitativamente
    with tempfile.TemporaryDirectory(prefix="sies_bench_") as tmp_str:
        tmp_dir = Path(tmp_str)
        csv_bench_path = tmp_dir / "silver_24m.csv"
        sqlite_path = tmp_dir / "silver_24m.sqlite"

        df_pd = pd.read_parquet(silver_path, columns=["anio_mes", "hora", "localidad", "tipo", "prioridad", "codigo_localidad"])
        total_rows = len(df_pd)
        df_pd.to_csv(csv_bench_path, index=False)

        conn = sqlite3.connect(sqlite_path)
        try:
            df_pd.to_sql("emergencias", conn, if_exists="replace", index=False)
            conn.execute("CREATE INDEX idx_mes_hora ON emergencias (anio_mes, hora)")
            conn.execute("CREATE INDEX idx_loc_mes ON emergencias (localidad, anio_mes)")
            conn.execute("CREATE INDEX idx_tipo_mes ON emergencias (tipo, anio_mes)")
            conn.commit()
        finally:
            conn.close()

        # 1. PySpark Optimizado (Parquet particionado + proyección + persist)
        opt_parts = optimal_partitions()
        spark.conf.set("spark.sql.shuffle.partitions", str(opt_parts))
        spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10485760")

        def spark_opt_queries():
            df_s = (
                spark.read.parquet(str(silver_path))
                .select("anio_mes", "hora", "localidad", "tipo")
                .persist(StorageLevel.MEMORY_AND_DISK)
            )
            try:
                q1 = df_s.groupBy("anio_mes", "hora").count().collect()
                q2 = df_s.groupBy("localidad", "anio_mes").count().collect()
                q3 = df_s.groupBy("tipo", "anio_mes").count().collect()
                return len(q1), len(q2), len(q3), sum(r["count"] for r in q1)
            finally:
                df_s.unpersist()

        res_spark_opt = _time_repetitions(spark_opt_queries, repetitions=repetitions)

        # 2. PySpark Sin Optimizar (CSV sin particionar + SortMergeJoin / 200 partitions + sin persist)
        dim_loc = build_dim_localidad(spark)
        dim_loc_csv = tmp_dir / "dim_loc.csv"
        dim_loc.toPandas().to_csv(dim_loc_csv, index=False)

        def spark_naive_queries():
            spark.conf.set("spark.sql.shuffle.partitions", "200")
            spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
            df_csv = spark.read.option("header", "true").option("inferSchema", "true").csv(str(csv_bench_path))
            dim_raw = spark.read.option("header", "true").option("inferSchema", "true").csv(str(dim_loc_csv))
            df_joined = df_csv.join(dim_raw.hint("MERGE"), on="codigo_localidad", how="inner")
            q1 = df_joined.groupBy("anio_mes", "hora").count().collect()
            q2 = df_joined.groupBy(df_csv["localidad"], "anio_mes").count().collect()
            q3 = df_joined.groupBy("tipo", "anio_mes").count().collect()
            return len(q1), len(q2), len(q3), sum(r["count"] for r in q1)

        res_spark_naive = _time_repetitions(spark_naive_queries, repetitions=repetitions)

        # Restaurar configuración óptima de Spark
        spark.conf.set("spark.sql.shuffle.partitions", str(opt_parts))
        spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10485760")

        # 3. Ablación detallada por optimización en Join + 3 queries
        def run_ablation_case(parts: int, broadcast: bool, use_parquet: bool, use_cache: bool) -> dict:
            spark.conf.set("spark.sql.shuffle.partitions", str(parts))
            spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10485760" if broadcast else "-1")
            dim_l = build_dim_localidad(spark)
            dim_t = build_dim_tipo(spark)
            dim_p = build_dim_prioridad(spark)

            def _exec():
                src_df = (
                    spark.read.parquet(str(silver_path)).select("anio_mes", "hora", "codigo_localidad", "tipo", "prioridad")
                    if use_parquet
                    else spark.read.option("header", "true").option("inferSchema", "true").csv(str(csv_bench_path))
                )
                joined = src_df.join(
                    F.broadcast(dim_l) if broadcast else dim_l.hint("MERGE"),
                    on="codigo_localidad",
                    how="inner",
                )
                if use_cache:
                    joined = joined.persist(StorageLevel.MEMORY_AND_DISK)
                try:
                    q1 = joined.groupBy("anio_mes", "hora").count().collect()
                    q2 = joined.groupBy(dim_l["localidad"], "anio_mes").count().collect()
                    q3 = joined.groupBy("tipo", "anio_mes").count().collect()
                    return len(q1), len(q2), len(q3), sum(r["count"] for r in q1)
                finally:
                    if use_cache:
                        joined.unpersist()

            metrics = _time_repetitions(_exec, repetitions=3)
            # Evitar referencias sin usar a dim_t/dim_p en linter
            _ = (dim_t, dim_p)
            return {"mean_s": metrics["mean_s"], "std_s": metrics["std_s"]}

        ablation = {
            "1_sin_optimizar_csv_200p_smj": run_ablation_case(200, False, False, False),
            "2_parquet_particionado_2x_cores": run_ablation_case(opt_parts, False, True, False),
            "3_parquet_2x_broadcast_join": run_ablation_case(opt_parts, True, True, False),
            "4_full_optimizado_persist": run_ablation_case(opt_parts, True, True, True),
        }

        # Restaurar SparkSession tras ablación
        spark.conf.set("spark.sql.shuffle.partitions", str(opt_parts))
        spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10485760")

        # 4. Polars (Lazy Parquet scan)
        parquet_glob = str(silver_path / "**" / "*.parquet")

        def polars_queries():
            lf = pl.scan_parquet(parquet_glob).select(["anio_mes", "hora", "localidad", "tipo"])
            q1 = lf.group_by(["anio_mes", "hora"]).len().collect()
            q2 = lf.group_by(["localidad", "anio_mes"]).len().collect()
            q3 = lf.group_by(["tipo", "anio_mes"]).len().collect()
            return len(q1), len(q2), len(q3), int(q1["len"].sum())

        res_polars = _time_repetitions(polars_queries, repetitions=repetitions)

        # 5. Pandas (CSV en memoria)
        def pandas_queries():
            pdf = pd.read_csv(csv_bench_path, usecols=["anio_mes", "hora", "localidad", "tipo"])
            q1 = pdf.groupby(["anio_mes", "hora"], observed=True).size()
            q2 = pdf.groupby(["localidad", "anio_mes"], observed=True).size()
            q3 = pdf.groupby(["tipo", "anio_mes"], observed=True).size()
            return len(q1), len(q2), len(q3), int(q1.sum())

        res_pandas = _time_repetitions(pandas_queries, repetitions=repetitions)

        # 6. SQLite (consultas agregadas indexadas)
        def sqlite_queries():
            c = sqlite3.connect(sqlite_path)
            try:
                q1 = c.execute("SELECT anio_mes, hora, COUNT(*) FROM emergencias GROUP BY anio_mes, hora").fetchall()
                q2 = c.execute("SELECT localidad, anio_mes, COUNT(*) FROM emergencias GROUP BY localidad, anio_mes").fetchall()
                q3 = c.execute("SELECT tipo, anio_mes, COUNT(*) FROM emergencias GROUP BY tipo, anio_mes").fetchall()
                return len(q1), len(q2), len(q3), sum(r[2] for r in q1)
            finally:
                c.close()

        res_sqlite = _time_repetitions(sqlite_queries, repetitions=repetitions)

        # Verificar equivalencia numérica exacta entre los 5 motores
        ref = res_spark_opt["result"]
        equivalence = {
            "PySpark Optimizado": res_spark_opt["result"] == ref,
            "PySpark Sin Optimizar": res_spark_naive["result"] == ref,
            "Polars (Lazy Parquet)": res_polars["result"] == ref,
            "Pandas (CSV)": res_pandas["result"] == ref,
            "SQLite (Indexado)": res_sqlite["result"] == ref,
        }
        if not all(equivalence.values()):
            raise SparkProcessingError(f"Equivalencia de motores fallida: {equivalence}")

        engines_summary = [
            {
                "motor": "Polars (Lazy Parquet)",
                "mean_s": res_polars["mean_s"],
                "std_s": res_polars["std_s"],
                "rss_peak_mib": res_polars["rss_peak_mib"],
                "equivalence_ok": equivalence["Polars (Lazy Parquet)"],
            },
            {
                "motor": "PySpark Optimizado",
                "mean_s": res_spark_opt["mean_s"],
                "std_s": res_spark_opt["std_s"],
                "rss_peak_mib": res_spark_opt["rss_peak_mib"],
                "equivalence_ok": equivalence["PySpark Optimizado"],
            },
            {
                "motor": "Pandas (CSV)",
                "mean_s": res_pandas["mean_s"],
                "std_s": res_pandas["std_s"],
                "rss_peak_mib": res_pandas["rss_peak_mib"],
                "equivalence_ok": equivalence["Pandas (CSV)"],
            },
            {
                "motor": "SQLite (Indexado)",
                "mean_s": res_sqlite["mean_s"],
                "std_s": res_sqlite["std_s"],
                "rss_peak_mib": res_sqlite["rss_peak_mib"],
                "equivalence_ok": equivalence["SQLite (Indexado)"],
            },
            {
                "motor": "PySpark Sin Optimizar",
                "mean_s": res_spark_naive["mean_s"],
                "std_s": res_spark_naive["std_s"],
                "rss_peak_mib": res_spark_naive["rss_peak_mib"],
                "equivalence_ok": equivalence["PySpark Sin Optimizar"],
            },
        ]

        # 7. Ensayo controlado de escalabilidad 1x-8x (PySpark Optimizado vs Pandas)
        df_base_spark = spark.read.parquet(str(silver_path)).select("anio_mes", "hora", "localidad", "tipo")
        scalability_rows = []
        for factor in scale_factors:
            scaled_df = df_base_spark
            for _ in range(factor - 1):
                scaled_df = scaled_df.unionByName(df_base_spark)

            scale_parquet = tmp_dir / f"scale_{factor}x.parquet"
            scaled_df.write.mode("overwrite").parquet(str(scale_parquet))

            t0 = time.perf_counter()
            df_s_scale = spark.read.parquet(str(scale_parquet)).persist(StorageLevel.MEMORY_AND_DISK)
            try:
                cnt_s = df_s_scale.count()
                _ = df_s_scale.groupBy("anio_mes", "localidad").count().collect()
                _ = df_s_scale.groupBy("tipo", "hora").count().collect()
            finally:
                df_s_scale.unpersist()
            spark_s = time.perf_counter() - t0
            spark_rss = _rss_mib()

            t1 = time.perf_counter()
            pdf_scale = pd.read_parquet(scale_parquet)
            _ = pdf_scale.groupby(["anio_mes", "localidad"], observed=True).size()
            _ = pdf_scale.groupby(["tipo", "hora"], observed=True).size()
            pandas_s = time.perf_counter() - t1
            pandas_rss = _rss_mib()
            del pdf_scale

            scalability_rows.append(
                {
                    "factor": f"{factor}x",
                    "factor_num": factor,
                    "meses_equivalentes": 24 * factor,
                    "registros": int(cnt_s),
                    "spark_opt_s": round(spark_s, 4),
                    "spark_throughput_rps": round(cnt_s / max(0.001, spark_s), 0),
                    "spark_rss_mib": spark_rss,
                    "pandas_s": round(pandas_s, 4),
                    "pandas_throughput_rps": round(cnt_s / max(0.001, pandas_s), 0),
                    "pandas_rss_mib": pandas_rss,
                    "oom_error": False,
                }
            )

    speedup_opt_vs_naive = round(res_spark_naive["mean_s"] / max(0.001, res_spark_opt["mean_s"]), 2)
    payload = {
        "total_rows_24m": int(total_rows),
        "repetitions": repetitions,
        "optimal_shuffle_partitions": opt_parts,
        "speedup_spark_opt_vs_naive": speedup_opt_vs_naive,
        "engines_24m": engines_summary,
        "ablation": ablation,
        "scalability_1x_8x": scalability_rows,
        "historical_u2_u3": HISTORICAL_BENCHMARKS,
    }
    (gold_dir / "benchmark_u5.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _export_benchmark_figures(payload, figuras_dir)
    logger.info(
        "Benchmarks completados | Spark Opt=%.3fs vs Naive=%.3fs (%.2fx) | 8x rows=%s",
        res_spark_opt["mean_s"],
        res_spark_naive["mean_s"],
        speedup_opt_vs_naive,
        f"{scalability_rows[-1]['registros']:,}",
    )
    return payload


def _export_benchmark_figures(payload: dict, figuras_dir: Path) -> None:
    """Genera gráficos PNG de alta resolución para el Reporte Técnico y las Slides."""
    engines = payload["engines_24m"]
    names = [e["motor"] for e in engines]
    means = [e["mean_s"] for e in engines]
    colors = ["#0F766E" if "Optimizado" in n or "Polars" in n else ("#9B2C3E" if "Sin" in n else "#475569") for n in names]

    fig1 = go.Figure(
        go.Bar(
            x=means,
            y=names,
            orientation="h",
            marker_color=colors,
            text=[f"{m:.3f} s" for m in means],
            textposition="outside",
        )
    )
    fig1.update_layout(
        title="Benchmark 24 Meses Reales (Q1+Q2+Q3) · Tiempo Medio (s)",
        xaxis={"title": "Segundos (menor es mejor)", "range": [0, max(means) * 1.18]},
        yaxis={"categoryorder": "total ascending"},
        paper_bgcolor="#FAF8F4",
        plot_bgcolor="#FAF8F4",
        font={"family": "Inter, Arial, sans-serif", "color": "#182433", "size": 14},
        margin={"l": 195, "r": 95, "t": 70, "b": 60},
        width=980,
        height=440,
    )

    # Figura 2: Ablación de optimizaciones PySpark
    ab_map = [
        ("1. Sin optimizar (CSV + 200p + SortMerge)", payload["ablation"]["1_sin_optimizar_csv_200p_smj"]["mean_s"], "#9B2C3E"),
        ("2. Parquet + Particiones 2x núcleos", payload["ablation"]["2_parquet_particionado_2x_cores"]["mean_s"], "#64748B"),
        ("3. + BroadcastHashJoin", payload["ablation"]["3_parquet_2x_broadcast_join"]["mean_s"], "#0D9488"),
        ("4. + Proyección + .persist()", payload["ablation"]["4_full_optimizado_persist"]["mean_s"], "#0F766E"),
    ]
    fig2 = go.Figure(
        go.Bar(
            x=[r[0] for r in ab_map],
            y=[r[1] for r in ab_map],
            marker_color=[r[2] for r in ab_map],
            text=[f"{r[1]:.3f} s" for r in ab_map],
            textposition="outside",
        )
    )
    fig2.update_layout(
        title=f"Impacto Acumulado de Optimizaciones PySpark ({payload['speedup_spark_opt_vs_naive']}x mejora total)",
        yaxis_title="Segundos (menor es mejor)",
        paper_bgcolor="#FAF8F4",
        plot_bgcolor="#FAF8F4",
        font={"family": "Inter, Arial, sans-serif", "color": "#182433", "size": 14},
        margin={"l": 70, "r": 40, "t": 70, "b": 90},
        width=980,
        height=440,
    )

    # Figura 3: Escalabilidad 1x-8x
    sc = payload["scalability_1x_8x"]
    fig3 = make_subplots(specs=[[{"secondary_y": True}]])
    fig3.add_trace(
        go.Scatter(
            x=[f"{r['factor']} ({r['registros']:,})" for r in sc],
            y=[r["spark_opt_s"] for r in sc],
            name="PySpark Optimizado (s)",
            mode="lines+markers",
            line={"color": "#0F766E", "width": 3},
            marker={"size": 9},
        ),
        secondary_y=False,
    )
    fig3.add_trace(
        go.Scatter(
            x=[f"{r['factor']} ({r['registros']:,})" for r in sc],
            y=[r["pandas_s"] for r in sc],
            name="Pandas Parquet (s)",
            mode="lines+markers+text",
            line={"color": "#9B2C3E", "width": 3, "dash": "dash"},
            marker={"size": 9},
        ),
        secondary_y=False,
    )
    fig3.add_trace(
        go.Bar(
            x=[f"{r['factor']} ({r['registros']:,})" for r in sc],
            y=[r["spark_throughput_rps"] for r in sc],
            name="Throughput Spark (filas/s)",
            marker_color="rgba(15, 118, 110, 0.20)",
        ),
        secondary_y=True,
    )
    fig3.update_layout(
        title="Escalabilidad Controlada 1x–8x (24M a 192M equivalentes) · Cero OOM",
        xaxis_title="Escala sobre dataset real 24M",
        paper_bgcolor="#FAF8F4",
        plot_bgcolor="#FAF8F4",
        font={"family": "Inter, Arial, sans-serif", "color": "#182433", "size": 13},
        legend={"orientation": "h", "y": -0.22},
        margin={"l": 70, "r": 70, "t": 70, "b": 100},
        width=980,
        height=460,
    )
    fig3.update_yaxes(title_text="Tiempo total (s)", secondary_y=False)
    fig3.update_yaxes(title_text="Throughput Spark (filas/s)", secondary_y=True)

    try:
        fig1.write_image(figuras_dir / "fig_benchmark_motores_24m.png", scale=2)
        fig2.write_image(figuras_dir / "fig_optimizaciones_spark.png", scale=2)
        fig3.write_image(figuras_dir / "fig_escalabilidad_1x_8x.png", scale=2)
    except Exception as exc:
        logger.warning("Exportación PNG de benchmarks omitida (entorno sin Chromium/Kaleido): %s", exc)
