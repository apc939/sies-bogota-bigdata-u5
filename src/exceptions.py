"""Excepciones de dominio y logger estructurado para el pipeline SIES U5."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from src.config import LOGS_DIR


class SiesPipelineError(Exception):
    """Excepción base del sistema de analítica SIES 123."""


class IngestionError(SiesPipelineError):
    """Fallo durante la descarga, verificación de integridad o lectura de fuentes."""


class SchemaValidationError(SiesPipelineError):
    """Incompatibilidad de columnas, codificación o conservación de registros."""


class SparkProcessingError(SiesPipelineError):
    """Error durante el procesamiento distribuido Bronze -> Silver -> Gold."""


class DashboardExportError(SiesPipelineError):
    """Error al construir cubos analíticos o exportar tableros interactivos."""


class ReportingError(SiesPipelineError):
    """Error al compilar el Reporte Técnico PDF, PPTX o guion de sustentación."""


def get_logger(name: str, log_file: Path | None = None) -> logging.Logger:
    """Configura un logger con salida estándar y archivo rotativo de auditoría."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        target_log = log_file or (LOGS_DIR / "pipeline_u5.log")
        file_handler = logging.FileHandler(target_log, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        pass

    logger.propagate = False
    return logger
