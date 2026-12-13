"""Generador del cuaderno maestro ejecutable en Google Colab (.ipynb)."""
from __future__ import annotations

from pathlib import Path

import nbformat as nbf

from src.config import AUTHORS, COURSE_NAME, INSTITUTION, NOTEBOOKS_DIR, PROFESSOR_NAME
from src.exceptions import get_logger

logger = get_logger(__name__)


def build_colab_notebook(output_path: Path | None = None) -> Path:
    """Construye el notebook End-to-End de Unidad 5 listo para Google Colab."""
    target = output_path or (NOTEBOOKS_DIR / "Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb")
    target.parent.mkdir(parents=True, exist_ok=True)

    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
        "colab": {"name": "Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb", "provenance": []},
    }

    authors_str = ", ".join(AUTHORS)
    cells = [
        nbf.v4.new_markdown_cell(
            f"# SIES 123 Bogotá · Pipeline End-to-End de Producción (Unidad 5)\n\n"
            f"**{INSTITUTION}** · **{COURSE_NAME}** · Prof. **{PROFESSOR_NAME}**  \n"
            f"**Integrantes:** {authors_str}\n\n"
            "Este cuaderno ejecuta el flujo productivo completo de **24 meses reales consecutivos** "
            "(`2024-11` a `2026-10`) de la Línea 123 de Bogotá en **Google Colab** (no Databricks):\n"
            "1. **Orquestación Prefect 3** (`@flow` / `@task`) con reintentos y manejo robusto de errores (`try-except`).\n"
            "2. **Ingesta CKAN resiliente** con resolución de *schema drift* y exclusión del duplicado `9b317edd`.\n"
            "3. **PySpark 3.5 optimizado**: proyección de columnas, `BroadcastHashJoin` sobre tablas dimensionales pequeñas, "
            "particionamiento `2–3×` núcleos + Parquet `anio/mes`, cuarentena JSONL y `.persist()`/`.unpersist()`.\n"
            "4. **Benchmarks y escalabilidad** (`PySpark Opt` vs `PySpark Naive` vs `Polars` vs `Pandas` vs `SQLite`, `1x–8x`).\n"
            "5. **Dashboard Ejecutivo Dual** alimentado exclusivamente desde el cubo Gold pre-agregado."
        ),
        nbf.v4.new_markdown_cell("## 1. Preparación del entorno (Google Colab / Local)"),
        nbf.v4.new_code_cell(
            "# @title Detectar entorno, clonar repositorio si es necesario e instalar dependencias\n"
            "import os\n"
            "import subprocess\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "IN_COLAB = 'COLAB_RELEASE_TAG' in os.environ or Path('/content').exists()\n"
            "REPO_URL = 'https://github.com/<USUARIO_GITHUB>/sies-bogota-bigdata-u5.git'\n\n"
            "if Path.cwd().name != 'sies-bogota-bigdata-u5' and (Path.cwd() / 'src').exists() is False:\n"
            "    if Path('/content/sies-bogota-bigdata-u5').exists():\n"
            "        os.chdir('/content/sies-bogota-bigdata-u5')\n"
            "    elif IN_COLAB and '<USUARIO_GITHUB>' not in REPO_URL:\n"
            "        subprocess.run(['git', 'clone', REPO_URL, '/content/sies-bogota-bigdata-u5'], check=True)\n"
            "        os.chdir('/content/sies-bogota-bigdata-u5')\n\n"
            "if str(Path.cwd()) not in sys.path:\n"
            "    sys.path.insert(0, str(Path.cwd()))\n\n"
            "if IN_COLAB:\n"
            "    subprocess.run(\n"
            "        [sys.executable, '-m', 'pip', 'install', '-q',\n"
            "         'pyspark>=3.5.0,<4.0.0', 'prefect>=3.0.0', 'polars>=1.0.0',\n"
            "         'plotly>=5.24.0', 'kaleido>=0.2.1', 'ipywidgets>=8.1.0',\n"
            "         'python-pptx>=1.0.0', 'psutil>=6.0.0', 'pypdf>=4.0.0'],\n"
            "        check=True,\n"
            "    )\n\n"
            "print('Directorio activo:', Path.cwd())\n"
            "print('Modo Google Colab:', IN_COLAB)"
        ),
        nbf.v4.new_markdown_cell("## 2. Ejecución End-to-End Orquestada con Prefect 3"),
        nbf.v4.new_code_cell(
            "from src.orchestration.prefect_pipeline import run_sies_pipeline\n\n"
            "resultado_pipeline = run_sies_pipeline(\n"
            "    allow_network=True,\n"
            "    run_benchmarks=True,\n"
            "    generate_docs=False,\n"
            "    benchmark_repetitions=5,\n"
            ")\n"
            "resultado_pipeline"
        ),
        nbf.v4.new_markdown_cell(
            "## 3. Auditoría de Calidad (24 Meses), *Schema Drift* y Plan Físico Spark"
        ),
        nbf.v4.new_code_cell(
            "import json\n"
            "import pandas as pd\n"
            "from src.config import GOLD_DIR\n\n"
            "auditoria = json.loads((GOLD_DIR / 'auditoria_calidad_24m.json').read_text(encoding='utf-8'))\n"
            "manifiesto = json.loads((GOLD_DIR / 'manifest_24m.json').read_text(encoding='utf-8'))\n"
            "plan_fisico = (GOLD_DIR / 'spark_physical_plan.txt').read_text(encoding='utf-8')\n\n"
            "print('Meses reales procesados:', manifiesto['total_months'])\n"
            "print('Filas entrada:', auditoria['filas_entrada'])\n"
            "print('Filas válidas:', auditoria['filas_validas'])\n"
            "print('Filas cuarentena:', auditoria['filas_cuarentena'], auditoria['cuarentena_por_motivo'])\n"
            "print('Conservación exacta:', auditoria['conservacion_verificada'])\n"
            "print('Shuffle partitions (2-3x núcleos):', auditoria['shuffle_partitions_usado'])\n"
            "print('Particiones físicas anio/mes:', auditoria['particiones_fisicas_anio_mes'])\n"
            "print('BroadcastHashJoin presente:', 'BroadcastHashJoin' in plan_fisico)\n"
            "print('\\n--- Extracto del Plan Físico PySpark ---')\n"
            "print('\\n'.join(plan_fisico.splitlines()[:25]))"
        ),
        nbf.v4.new_markdown_cell("## 4. Benchmark Comparativo (5 Motores) y Escalabilidad `1x–8x`"),
        nbf.v4.new_code_cell(
            "bench = json.loads((GOLD_DIR / 'benchmark_u5.json').read_text(encoding='utf-8'))\n"
            "print('Speedup PySpark Optimizado vs Sin Optimizar:', bench['speedup_spark_opt_vs_naive'], 'x')\n"
            "display(pd.DataFrame(bench['engines_24m']))\n"
            "display(pd.DataFrame(bench['scalability_1x_8x']))"
        ),
        nbf.v4.new_markdown_cell(
            "## 5. Dashboard Ejecutivo Interactivo (Cubo Gold PySpark)\n"
            "Los 4 filtros consultan exclusivamente `data/gold/dashboard_cube.json` sin cargar los CSV crudos."
        ),
        nbf.v4.new_code_cell(
            "from src.visualization.colab_panel import create_colab_dashboard\n\n"
            "panel = create_colab_dashboard()"
        ),
        nbf.v4.new_markdown_cell("## 6. Verificación Automatizada (`pytest`) y Descarga del Dashboard HTML"),
        nbf.v4.new_code_cell(
            "import subprocess, sys\n"
            "from pathlib import Path\n\n"
            "res_test = subprocess.run(\n"
            "    [sys.executable, '-m', 'pytest', '-q', 'tests/test_ingestion_and_schema.py',\n"
            "     'tests/test_spark_pipeline_optimizations.py', 'tests/test_prefect_and_dashboard.py'],\n"
            "    capture_output=True, text=True\n"
            ")\n"
            "print(res_test.stdout)\n"
            "assert res_test.returncode == 0, res_test.stderr\n\n"
            "dash_html = Path('dashboard/Dashboard_Ejecutivo_SIES_U5.html')\n"
            "print('Dashboard HTML listo:', dash_html, dash_html.exists())\n"
            "if 'google.colab' in sys.modules and dash_html.exists():\n"
            "    from google.colab import files\n"
            "    files.download(str(dash_html))"
        ),
    ]

    nb.cells = cells
    nbf.write(nb, target)
    logger.info("Notebook Google Colab generado en %s", target)
    return target
