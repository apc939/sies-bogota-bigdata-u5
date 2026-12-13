"""Gestión de SparkSession optimizada para Colab y ejecución local."""
from __future__ import annotations

import os
import subprocess
import sys
from pyspark.sql import SparkSession

from src.config import detect_cpu_cores, optimal_partitions
from src.exceptions import SparkProcessingError, get_logger

logger = get_logger(__name__)


def ensure_java_home() -> str | None:
    """Detecta y configura JAVA_HOME (preferencia Java 11/17) en macOS/Linux si falta."""
    current = os.environ.get("JAVA_HOME")
    if current:
        return current
    for version in ("11", "17"):
        try:
            out = subprocess.check_output(
                ["/usr/libexec/java_home", "-v", version],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out:
                os.environ["JAVA_HOME"] = out
                return out
        except Exception:
            continue
    return None


def build_spark_session(
    app_name: str = "SIES-Bogota-U5",
    shuffle_partitions: int | None = None,
    enable_broadcast: bool = True,
    enable_aqe: bool = True,
    driver_memory: str = "2g",
) -> SparkSession:
    """Construye una SparkSession configurada con particionamiento 2-3x núcleos y AQE."""
    try:
        ensure_java_home()
        os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
        os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
        cores = detect_cpu_cores()
        partitions = shuffle_partitions if shuffle_partitions is not None else optimal_partitions(cores)
        broadcast_threshold = "10485760" if enable_broadcast else "-1"

        builder = (
            SparkSession.builder.appName(app_name)
            .master("local[*]")
            .config("spark.driver.memory", driver_memory)
            .config("spark.sql.shuffle.partitions", str(partitions))
            .config("spark.default.parallelism", str(partitions))
            .config("spark.sql.adaptive.enabled", "true" if enable_aqe else "false")
            .config("spark.sql.autoBroadcastJoinThreshold", broadcast_threshold)
            .config("spark.sql.parquet.compression.codec", "snappy")
            .config("spark.sql.ansi.enabled", "false")
            .config("spark.sql.legacy.timeParserPolicy", "LEGACY")
            .config("spark.ui.showConsoleProgress", "false")
        )
        spark = builder.getOrCreate()
        spark.sparkContext.setLogLevel("ERROR")
        logger.info(
            "SparkSession lista (%s) | cores=%s | shuffle_partitions=%s | broadcast=%s | aqe=%s",
            spark.version,
            cores,
            partitions,
            enable_broadcast,
            enable_aqe,
        )
        return spark
    except Exception as exc:
        raise SparkProcessingError(f"Error inicializando SparkSession: {exc}") from exc
