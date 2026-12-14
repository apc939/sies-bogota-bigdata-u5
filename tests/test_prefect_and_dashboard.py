"""Pruebas TDD de orquestación Prefect 3, cubo Gold, gráficos Plotly y Dashboard HTML."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from src.ingestion.ckan_ingestor import harmonize_csv_to_staging
from src.orchestration.prefect_pipeline import task_build_gold_cubes, task_curate_silver_spark
from src.spark_pipeline.bronze_to_silver import run_bronze_to_silver
from src.spark_pipeline.silver_to_gold import run_silver_to_gold
from src.visualization.charts import aggregate_cube, build_seven_figures
from src.visualization.colab_panel import create_colab_dashboard
from src.visualization.html_dashboard import build_executive_dashboard_html


def test_cube_aggregation_seven_figures_and_html_dashboard(spark_session, tmp_path: Path):
    raw_dir = tmp_path / "raw"
    staging_dir = tmp_path / "staging"
    silver_dir = tmp_path / "silver"
    quarantine_dir = tmp_path / "quarantine"
    gold_dir = tmp_path / "gold"
    raw_dir.mkdir()

    (raw_dir / "SIES_2025-02.csv").write_text(
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;TIPO_INCIDENTE;PRIORIDAD_FINAL\n"
        "2025-02-10 10:00:00;8;HERIDO - HERIDOS ACCIDENTALES;Alta\n"
        "2025-02-10 10:30:00;8;HERIDO - HERIDOS ACCIDENTALES;Critica\n",
        encoding="utf-8",
    )
    (raw_dir / "SIES_2026-02.csv").write_text(
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;TIPO_INCIDENTE;PRIORIDAD_FINAL\n"
        "2026-02-10 10:15:00;11;ENFERMO;Media\n",
        encoding="utf-8",
    )
    harmonize_csv_to_staging(raw_dir / "SIES_2025-02.csv", staging_dir / "SIES_2025-02.csv", "2025-02")
    harmonize_csv_to_staging(raw_dir / "SIES_2026-02.csv", staging_dir / "SIES_2026-02.csv", "2026-02")

    run_bronze_to_silver(
        spark_session,
        staging_dir=staging_dir,
        silver_dir=silver_dir,
        quarantine_dir=quarantine_dir,
        gold_dir=gold_dir,
        shuffle_partitions=4,
    )
    gold_summary = run_silver_to_gold(
        spark_session,
        silver_dir=silver_dir,
        gold_dir=gold_dir,
        gold_parquet_dir=gold_dir / "parquet",
    )
    cube = json.loads(Path(gold_summary["cube_path"]).read_text(encoding="utf-8"))

    # Validar filtros sincronizados y las 7 figuras
    agg_all = aggregate_cube(cube)
    assert agg_all["indicadores"]["registros"] == 3
    figs = build_seven_figures(cube, agg_all)
    assert set(figs.keys()) == {"diario", "calor", "localidades", "tipos", "prioridades", "semana", "yoy"}

    agg_kennedy = aggregate_cube(cube, localidad="Kennedy")
    assert agg_kennedy["indicadores"]["registros"] == 2

    agg_empty = aggregate_cube(cube, localidad="Kennedy", tipo="Enfermo")
    assert agg_empty["indicadores"]["registros"] == 0

    # Validar HTML standalone generado
    html_out = build_executive_dashboard_html(
        cube_path=Path(gold_summary["cube_path"]),
        output_path=tmp_path / "dash.html",
    )
    html_txt = html_out.read_text(encoding="utf-8")
    assert 'id="f-ciclo"' in html_txt
    assert 'id="f-localidad"' in html_txt
    assert 'id="f-tipo"' in html_txt
    assert 'id="f-prioridad"' in html_txt
    assert 'role="region"' in html_txt
    assert "const CUBE =" in html_txt


def test_prefect_tasks_are_registered_prefect_objects():
    assert hasattr(task_curate_silver_spark, "fn")
    assert hasattr(task_build_gold_cubes, "fn")


def test_colab_panel_renders_iframe_srcdoc_and_updates_on_filter_and_reset(tmp_path: Path):
    cube_path = Path("data/gold/dashboard_cube.json")
    assert cube_path.exists()
    with patch("IPython.display.display"):
        panel = create_colab_dashboard(cube_path=cube_path)

    initial_html = panel["panel_html"].value
    assert "<iframe" in initial_html
    assert "srcdoc=" in initial_html
    assert "SIES 123 Bogotá" in initial_html

    panel["localidad"].value = "Kennedy"
    kennedy_html = panel["panel_html"].value
    assert kennedy_html != initial_html
    assert "Localidades: &lt;strong&gt;1&lt;/strong&gt;" in kennedy_html

    panel["reset"].click()
    assert panel["localidad"].value == "Todas"
    reset_html = panel["panel_html"].value
    assert "Localidades: &lt;strong&gt;20&lt;/strong&gt;" in reset_html
    assert "Registros: &lt;strong&gt;243,132&lt;/strong&gt;" in reset_html
