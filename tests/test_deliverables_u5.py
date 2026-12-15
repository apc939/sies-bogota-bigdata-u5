"""Auditoría de caja negra sobre los entregables finales de Unidad 5."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from pptx import Presentation
from pypdf import PdfReader

from src.config import (
    DASHBOARD_DIR,
    DOCS_DIR,
    GOLD_DIR,
    NOTEBOOKS_DIR,
    PRESENTACION_DIR,
    REPO_ROOT,
    U3_RAW_READONLY_DIR,
)


def test_u3_readonly_data_lake_not_modified():
    # Si la carpeta U3 existe en este workspace, verificar que conserva exactamente sus 12 CSV
    if U3_RAW_READONLY_DIR.exists():
        csvs = sorted(p.name for p in U3_RAW_READONLY_DIR.glob("SIES_*.csv"))
        assert len(csvs) == 12
        assert csvs[0] == "SIES_2025-10.csv"
        assert csvs[-1] == "SIES_2026-09.csv"


def test_gold_outputs_and_24_real_months_metrics():
    manifest = json.loads((GOLD_DIR / "manifest_24m.json").read_text(encoding="utf-8"))
    audit = json.loads((GOLD_DIR / "auditoria_calidad_24m.json").read_text(encoding="utf-8"))
    bench = json.loads((GOLD_DIR / "benchmark_u5.json").read_text(encoding="utf-8"))

    assert manifest["total_months"] == 24
    assert audit["conservacion_verificada"] is True
    assert audit["broadcast_hash_join_verificado"] is True
    assert audit["particiones_fisicas_anio_mes"] == 24
    assert audit["tipos_fuera_catalogo_base"] == []
    assert len(bench["engines_24m"]) == 5
    assert all(e["equivalence_ok"] for e in bench["engines_24m"])
    assert len(bench["scalability_1x_8x"]) == 4
    assert all(not r["oom_error"] for r in bench["scalability_1x_8x"])


def test_pdf_report_deliverable_valid_and_populated():
    pdf_path = DOCS_DIR / "Reporte_Tecnico_Final_U5.pdf"
    assert pdf_path.exists() and pdf_path.stat().st_size > 100_000
    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) >= 7
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "BroadcastHashJoin" in full_text
    assert "Prefect 3" in full_text
    assert "9b317edd" in full_text
    assert "Google Colab" in full_text


def test_pptx_presentation_has_15_slides_and_4_4_4_structure():
    pptx_path = PRESENTACION_DIR / "Sustentacion_Ejecutiva_U5.pptx"
    assert pptx_path.exists() and pptx_path.stat().st_size > 100_000
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 15
    for shot in ("dash_vista_general_24m.png", "dash_filtro_anio2.png", "dash_filtro_kennedy_heridos.png"):
        assert (DOCS_DIR / "evidencias" / shot).exists()
    all_text = "\n".join(
        shape.text
        for slide in prs.slides
        for shape in slide.shapes
        if shape.has_text_frame
    ).upper()
    assert "DEMO DEL DASHBOARD" in all_text
    assert "OPTIMIZACIONES PYSPARK" in all_text
    assert "CONCLUSIONES DE NEGOCIO" in all_text


def test_dashboard_html_notebook_script_and_readme():
    dash = DASHBOARD_DIR / "Dashboard_Ejecutivo_SIES_U5.html"
    assert dash.exists() and dash.stat().st_size > 1_000_000

    script = DOCS_DIR / "Guion_Video_Sustentacion_U5.md"
    assert script.exists() and "Bloque 1" in script.read_text(encoding="utf-8")

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Google Colab" in readme
    assert "https://github.com/apc939/sies-bogota-bigdata-u5.git" in readme
    assert "hugofrancotr@gmail.com" not in readme
    assert "Broadcast" in readme
    for idx in (1, 2, 3):
        ev_name = f"colab_ejecucion_exitosa{idx}.png"
        assert ev_name in readme
        assert (DOCS_DIR / "evidencias" / ev_name).exists()

    nb_path = NOTEBOOKS_DIR / "Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code_cells) >= 6
    for cell in code_cells:
        src = "".join(cell["source"])
        # Validar sintaxis Python compilable de cada celda
        ast.parse(src)
