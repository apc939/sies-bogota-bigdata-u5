"""Configuración central, rutas portables y parámetros de cómputo para SIES U5."""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
STAGING_DIR = DATA_DIR / "staging"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
GOLD_PARQUET_DIR = GOLD_DIR / "parquet"
QUARANTINE_DIR = DATA_DIR / "quarantine"

DOCS_DIR = REPO_ROOT / "docs"
FIGURAS_DIR = DOCS_DIR / "figuras"
EVIDENCIAS_DIR = DOCS_DIR / "evidencias"
DASHBOARD_DIR = REPO_ROOT / "dashboard"
PRESENTACION_DIR = REPO_ROOT / "presentacion"
NOTEBOOKS_DIR = REPO_ROOT / "notebooks"
LOGS_DIR = REPO_ROOT / "logs"

# Ruta de solo lectura al Data Lake de Unidad 3 (si existe localmente)
U3_RAW_READONLY_DIR = (
    REPO_ROOT.parent.parent / "U3_almacenamiento_y_pipelines" / "Actividad 3" / "Datos" / "raw"
)

# Ventana oficial de 24 meses reales consecutivos (2 ciclos anuales completos)
WINDOW_START = "2024-11-01"
WINDOW_END_EXCLUSIVE = "2026-11-01"
YEAR1_START = "2024-11-01"
YEAR1_END_EXCLUSIVE = "2025-11-01"
YEAR2_START = "2025-11-01"
YEAR2_END_EXCLUSIVE = "2026-11-01"

YEAR1_LABEL = "Año 1 (Nov 2024–Oct 2025)"
YEAR2_LABEL = "Año 2 (Nov 2025–Oct 2026)"

AUTHORS = [
    "Andres Eduardo Parra Charris",
    "Cristian Alonso Cardona Vega",
    "John Harold Diaz Gonzalez",
    "Luis Felipe Mora Lobo",
    "John David Gonzalez Alzate",
]
INSTITUTION = "Universidad de La Sabana · Maestría en Analítica Aplicada"
COURSE_NAME = "Herramientas de Big Data"
PROFESSOR_NAME = "Hugo Franco Triana"
GITHUB_SHARE_EMAIL = "hugofrancotr@gmail.com"


def is_colab() -> bool:
    """Detecta si el código se ejecuta dentro de Google Colab."""
    return "COLAB_RELEASE_TAG" in os.environ or Path("/content").exists()


def detect_cpu_cores() -> int:
    """Retorna el número de núcleos disponibles (mínimo 1)."""
    return max(1, os.cpu_count() or 2)


def optimal_partitions(cores: int | None = None) -> int:
    """Calcula el particionamiento óptimo en el rango 2x a 3x núcleos disponibles."""
    n_cores = cores if cores is not None else detect_cpu_cores()
    # 2x núcleos (acotado entre 4 y 24 para evitar overhead de archivos pequeños)
    return max(4, min(24, 2 * n_cores))


def ensure_directories() -> None:
    """Crea la estructura de carpetas requerida por el pipeline."""
    for folder in (
        DATA_DIR,
        RAW_DIR,
        STAGING_DIR,
        SILVER_DIR,
        GOLD_DIR,
        GOLD_PARQUET_DIR,
        QUARANTINE_DIR,
        DOCS_DIR,
        FIGURAS_DIR,
        EVIDENCIAS_DIR,
        DASHBOARD_DIR,
        PRESENTACION_DIR,
        NOTEBOOKS_DIR,
        LOGS_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)
