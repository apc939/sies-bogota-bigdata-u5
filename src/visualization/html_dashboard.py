"""Generador del Dashboard Ejecutivo HTML standalone desde el cubo Gold de PySpark."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from plotly.offline import get_plotlyjs

from src.config import DASHBOARD_DIR, GOLD_DIR
from src.exceptions import DashboardExportError, get_logger

logger = get_logger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def build_executive_dashboard_html(
    cube_path: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Empaqueta Plotly.js + cubo Gold en un HTML standalone con filtros interactivos."""
    cube_file = cube_path or (GOLD_DIR / "dashboard_cube.json")
    if not cube_file.exists():
        raise DashboardExportError(f"Falta el cubo Gold en {cube_file}")

    target = output_path or (DASHBOARD_DIR / "Dashboard_Ejecutivo_SIES_U5.html")
    target.parent.mkdir(parents=True, exist_ok=True)

    styles = (TEMPLATES_DIR / "dashboard_ejecutivo.css").read_text(encoding="utf-8")
    template_str = (TEMPLATES_DIR / "dashboard_ejecutivo.html").read_text(encoding="utf-8")
    cube_json = cube_file.read_text(encoding="utf-8")

    # Sustitución literal para evitar colisiones con '$' dentro de plotly.js minificado
    html_content = (
        template_str.replace("$styles", styles)
        .replace("$plotly_js", get_plotlyjs())
        .replace("$cube_json", cube_json)
        .replace("$generated_at", datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    target.write_text(html_content, encoding="utf-8")
    logger.info(
        "Dashboard Ejecutivo HTML exportado en %s (%.2f MiB)",
        target,
        target.stat().st_size / (1024 * 1024),
    )
    return target
