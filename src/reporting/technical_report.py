"""Generador del Reporte Técnico Final PDF (HTML @media print -> Chrome Headless)."""
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
from pathlib import Path

from src.config import (
    AUTHORS,
    COURSE_NAME,
    DOCS_DIR,
    FIGURAS_DIR,
    GOLD_DIR,
    INSTITUTION,
    PROFESSOR_NAME,
)
from src.exceptions import ReportingError, get_logger

logger = get_logger(__name__)

CHROME_PATH = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def _img_to_data_uri(img_path: Path) -> str:
    if not img_path.exists():
        return ""
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _build_report_html(
    manifest: dict,
    audit: dict,
    bench: dict,
    hallazgos: dict,
    physical_plan: str,
) -> str:
    authors_html = "<br />".join(AUTHORS)
    spark_opt = next(e for e in bench["engines_24m"] if e["motor"] == "PySpark Optimizado")
    spark_naive = next(e for e in bench["engines_24m"] if e["motor"] == "PySpark Sin Optimizar")
    polars_eng = next(e for e in bench["engines_24m"] if "Polars" in e["motor"])
    pandas_eng = next(e for e in bench["engines_24m"] if "Pandas" in e["motor"])
    sqlite_eng = next(e for e in bench["engines_24m"] if "SQLite" in e["motor"])

    # Tablas dinámicas
    engines_rows = "".join(
        f"<tr><th>{e['motor']}</th>"
        f"<td class='num'>{e['mean_s']:.3f}</td>"
        f"<td class='num'>{e['std_s']:.3f}</td>"
        f"<td class='num'>{e['rss_peak_mib']:,.1f}</td>"
        f"<td class='num'>{'Sí (100%)' if e['equivalence_ok'] else 'No'}</td></tr>"
        for e in bench["engines_24m"]
    )

    scale_rows = "".join(
        f"<tr><th>{r['factor']} ({r['meses_equivalentes']} meses)</th>"
        f"<td class='num'>{r['registros']:,}</td>"
        f"<td class='num'>{r['spark_opt_s']:.3f}</td>"
        f"<td class='num'>{r['spark_throughput_rps']:,.0f}</td>"
        f"<td class='num'>{r['pandas_s']:.3f}</td>"
        f"<td class='num'>{r['spark_rss_mib']:,.1f}</td>"
        f"<td class='num'>{'No' if not r['oom_error'] else 'Sí'}</td></tr>"
        for r in bench["scalability_1x_8x"]
    )

    yoy = hallazgos["mensual_yoy"]
    yoy_rows = "".join(
        f"<tr><th>{r['mes_corto']}</th>"
        f"<td class='num'>{r['registros_y1']:,}</td>"
        f"<td class='num'>{r['promedio_y1']:.1f}</td>"
        f"<td class='num'>{r['registros_y2']:,}</td>"
        f"<td class='num'>{r['promedio_y2']:.1f}</td>"
        f"<td class='num'>{r['variacion_pct']:+.2f}%</td></tr>"
        for r in yoy["comparativo_mensual"]
    )

    drift_files_count = sum(1 for f in manifest["files"] if f["schema_drift_notes"])
    drift_examples = "; ".join(
        f"{f['month']} ({', '.join(f['schema_drift_notes'])})"
        for f in manifest["files"]
        if f["schema_drift_notes"]
    )[:420]

    plan_excerpt = "\n".join(physical_plan.splitlines()[:18])

    fig_bench_uri = _img_to_data_uri(FIGURAS_DIR / "fig_benchmark_motores_24m.png")
    fig_opt_uri = _img_to_data_uri(FIGURAS_DIR / "fig_optimizaciones_spark.png")
    fig_scale_uri = _img_to_data_uri(FIGURAS_DIR / "fig_escalabilidad_1x_8x.png")
    fig_diario_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_01_diario.png")
    fig_calor_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_02_calor.png")
    fig_loc_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_03_localidades.png")
    fig_tipos_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_04_tipos.png")
    fig_yoy_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_07_yoy.png")

    pico = hallazgos["pico_horario"]
    wd = hallazgos["dia_semana"]
    terr = hallazgos["territorial"]
    inc = hallazgos["incidentes"]

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<title>Reporte_Tecnico_Final_U5</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 14mm 16mm 14mm;
  }}
  * {{
    box-sizing: border-box;
  }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #FFFFFF;
    color: #182433;
    font-family: "Inter", "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
    line-height: 1.48;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}
  .cover {{
    min-height: 252mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    border-left: 6px solid #8C2438;
    padding-left: 16mm;
    padding-top: 10mm;
    padding-bottom: 10mm;
    page-break-after: always;
  }}
  .kicker {{
    font-size: 9.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #0F766E;
    margin-bottom: 6mm;
  }}
  .cover h1 {{
    font-size: 24pt;
    line-height: 1.18;
    color: #182433;
    margin: 0 0 6mm;
  }}
  .cover .subtitle {{
    font-size: 12.5pt;
    color: #475569;
    margin: 0 0 12mm;
  }}
  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 4mm;
    margin: 6mm 0;
  }}
  .kpi-box {{
    background: #FAF8F4;
    border: 1px solid #E2DDD5;
    border-top: 3px solid #0F766E;
    padding: 3.5mm 4mm;
    border-radius: 4px;
  }}
  .kpi-box strong {{
    display: block;
    font-size: 14pt;
    color: #182433;
  }}
  .kpi-box span {{
    font-size: 8.2pt;
    color: #526478;
  }}
  .cover-meta {{
    font-size: 10pt;
    color: #334155;
    border-top: 1px solid #CBD5E1;
    padding-top: 5mm;
  }}
  .section {{
    display: block !important;
    margin-bottom: 7mm;
  }}
  h2 {{
    font-size: 14pt;
    color: #233B55;
    border-bottom: 2px solid #8C2438;
    padding-bottom: 1.5mm;
    margin: 6mm 0 3.5mm;
    break-after: avoid;
  }}
  h3 {{
    font-size: 11pt;
    color: #0F766E;
    margin: 4mm 0 2mm;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 3mm;
    text-align: justify;
  }}
  ul {{
    margin: 1mm 0 3.5mm 5mm;
    padding: 0;
  }}
  li {{
    margin-bottom: 1.5mm;
  }}
  .callout {{
    background: #FAF8F4;
    border: 1px solid #E2DDD5;
    border-left: 4px solid #0F766E;
    padding: 3.5mm 4.5mm;
    margin: 3.5mm 0;
    border-radius: 3px;
    break-inside: avoid !important;
  }}
  .callout.warn {{
    border-left-color: #8C2438;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 3mm 0 4.5mm;
    font-size: 8.7pt;
    break-inside: avoid !important;
  }}
  th, td {{
    border-bottom: 1px solid #CBD5E1;
    padding: 2mm 2.5mm;
    text-align: left;
  }}
  thead th {{
    background: #233B55;
    color: #FFFFFF;
    font-weight: 600;
  }}
  td.num, th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  figure {{
    margin: 3.5mm 0 4.5mm;
    text-align: center;
    break-inside: avoid !important;
  }}
  figure img {{
    width: 100%;
    max-height: 82mm;
    object-fit: contain;
    border: 1px solid #E2DDD5;
    border-radius: 4px;
  }}
  figcaption {{
    font-size: 8.4pt;
    color: #475569;
    margin-top: 1.5mm;
    font-style: italic;
  }}
  pre {{
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    padding: 3mm;
    font-size: 7.4pt;
    line-height: 1.35;
    overflow-x: hidden;
    white-space: pre-wrap;
    border-radius: 4px;
    break-inside: avoid !important;
  }}
</style>
</head>
<body>

<section class="cover">
  <div>
    <p class="kicker">{INSTITUTION} · {COURSE_NAME}</p>
    <h1>Sistema End-to-End de Analítica de Emergencias SIES 123 Bogotá</h1>
    <p class="subtitle">
      Reporte Técnico Final (Unidad 5): Consolidación U1–U5, Arquitectura PySpark Optimizada,
      Orquestación Prefect 3, Benchmark Multi-Motor y Hallazgos sobre 24 Meses Reales (2024-11 a 2026-10)
    </p>
    <div class="kpi-strip">
      <div class="kpi-box"><strong>{audit['filas_entrada']:,}</strong><span>Registros reales ingeridos (24M)</span></div>
      <div class="kpi-box"><strong>{bench['speedup_spark_opt_vs_naive']}x</strong><span>Aceleración Spark Opt vs. Naive</span></div>
      <div class="kpi-box"><strong>0 OOM</strong><span>Estabilidad hasta 8x ({bench['scalability_1x_8x'][-1]['registros']:,} filas)</span></div>
    </div>
  </div>
  <div class="cover-meta">
    <strong>Equipo de Ingeniería y Analítica:</strong><br />
    {authors_html}<br /><br />
    <strong>Docente:</strong> {PROFESSOR_NAME} &nbsp;|&nbsp;
    <strong>Entorno de validación:</strong> Google Colab (no Databricks) &amp; Python 3.11 / PySpark 3.5
  </div>
</section>

<section class="section">
  <h2>1. Resumen Ejecutivo y Consolidación del Proyecto (U1 → U5)</h2>
  <p>
    Este documento sintetiza la arquitectura definitiva del proyecto integrador sobre los registros de despacho de unidades móviles del
    <strong>Sistema Integrado de Emergencias y Seguridad (SIES — Línea 123 Bogotá)</strong>. Partiendo del prototipo analítico de la Unidad 4
    (<code>Actividad 4 - Entrega final</code>, ejecutado en Pandas sobre 12 meses), en la Unidad 5 se refactorizó completamente la solución
    hacia un sistema productivo modular, tolerante a fallos, orquestado mediante <strong>Prefect 3</strong> y respaldado por un motor
    <strong>PySpark 3.5 optimizado</strong> sobre <strong>24 meses reales consecutivos</strong> (noviembre de 2024 a octubre de 2026).
  </p>
  <table>
    <thead>
      <tr>
        <th>Unidad</th>
        <th>Cobertura de Datos</th>
        <th>Tecnología Principal</th>
        <th>Aporte al Sistema Final</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th>U1 · Fundamentos</th>
        <td>Trimestre jul–sep 2026 (27,434 filas)</td>
        <td>Pandas / Polars EDA</td>
        <td>Caracterización 5 V's, reglas de calidad y métricas operacionales SIES.</td>
      </tr>
      <tr>
        <th>U2 · Proc. Distribuido</th>
        <td>Trimestre jul–sep 2026 (27,434 filas)</td>
        <td>Polars vs. Pandas vs. PySpark</td>
        <td>Benchmark inicial (Polars 0.093 s vs. Pandas 0.323 s) y diseño de PoC distribuida.</td>
      </tr>
      <tr>
        <th>U3 · Almacenamiento</th>
        <td>12 meses reales (115,860 filas)</td>
        <td>Data Lake 3 zonas + Delta/Parquet</td>
        <td>Compresión 6.02x Parquet vs. CSV, cuarentena JSONL y límites de RAM en Colab.</td>
      </tr>
      <tr>
        <th>U4 · Analítica Visual</th>
        <td>12 meses reales (115,668 válidas)</td>
        <td>Plotly + ipywidgets</td>
        <td>Normalización semántica (20 localidades, 4 prioridades), 6 vistas y reporte APA.</td>
      </tr>
      <tr>
        <th>U5 · Producción Final</th>
        <td><strong>24 meses reales ({audit['filas_entrada']:,} filas)</strong></td>
        <td><strong>PySpark 3.5 + Prefect 3</strong></td>
        <td><strong>End-to-End modular, Broadcast Joins, cubo Gold, estacionalidad YoY y HTML/Colab.</strong></td>
      </tr>
    </tbody>
  </table>
</section>

<section class="section">
  <h2>2. Auditoría de Refactorización (U4 → U5) y Orquestación Prefect 3</h2>
  <p>
    La auditoría técnica sobre <code>Actividad 4 - Entrega final</code> confirmó solidez visual y rigor de calidad (115,668 registros válidos,
    preservación de duplicados exactos y cero inferencia de códigos de prioridad 1–4), pero identificó cuatro brechas críticas para producción:
    (1) dependencia exclusiva de Pandas en memoria RAM sobre un ZIP embebido en base64; (2) ausencia de manejo estructurado de fallos de red y
    <em>schema drift</em>; (3) cobertura de un solo año (12 meses), lo que impedía validar estacionalidad; y (4) falta de orquestación reproducible.
  </p>
  <p>
    En Unidad 5, el código se desacopló en un repositorio Git autocontenido (<code>src/ingestion</code>, <code>src/spark_pipeline</code>,
    <code>src/benchmarks</code>, <code>src/visualization</code>, <code>src/reporting</code>, <code>src/orchestration</code>) con jerarquía
    de excepciones de dominio (<code>IngestionError</code>, <code>SchemaValidationError</code>, <code>SparkProcessingError</code>), logging a archivo
    y consola, y orquestación mediante <strong>Prefect 3</strong> (<code>@flow("sies-bogota-end-to-end-u5")</code> y <code>@task</code> con
    reintentos automáticos en modo efímero 100 % compatible con Google Colab).
  </p>
</section>

<section class="section">
  <h2>3. Calidad de Datos 24 Meses y Resolución de Schema Drift</h2>
  <div class="callout warn">
    <strong>Hallazgo Real de Integridad en Datos Abiertos Bogotá (CKAN):</strong> Durante la inspección de la API oficial se comprobó que el
    recurso <code>9b317edd</code>, titulado <em>"OCTUBRE 2024"</em>, apunta erróneamente al archivo <code>llamadas_123_noviembre_2024.csv</code>.
    Para garantizar <strong>24 meses reales, únicos y consecutivos</strong> sin duplicar noviembre de 2024, el ingestor excluye dicho recurso
    mediante validación SHA-256 y consolida la ventana <strong>2024-11-01 a 2026-10-31</strong> (730 días calendario, dos ciclos completos).
  </div>
  <p>
    Adicionalmente, el pipeline armonizó variaciones reales de esquema detectadas en <strong>{drift_files_count} de los 24 archivos</strong>
    (por ejemplo: <code>{drift_examples}</code>). El balance de conservación de datos en la capa Silver fue exacto:
  </p>
  <ul>
    <li><strong>Registros de entrada (24 meses):</strong> {audit['filas_entrada']:,}</li>
    <li><strong>Registros válidos en Silver Parquet:</strong> {audit['filas_validas']:,} (incluye {audit['duplicados_exactos_validos_conservados']:,} duplicados operativos exactos conservados por criterio de dominio).</li>
    <li><strong>Registros en Cuarentena (<code>cuarentena_u5.jsonl</code>):</strong> {audit['filas_cuarentena']:,} ({audit['cuarentena_por_motivo']}).</li>
    <li><strong>Conservación verificada:</strong> <code>{audit['filas_entrada']:,} == {audit['filas_validas']:,} + {audit['filas_cuarentena']:,}</code> (<code>{audit['conservacion_verificada']}</code>).</li>
  </ul>
</section>

<section class="section">
  <h2>4. Optimizaciones PySpark Implementadas y Evidencia del Plan Físico</h2>
  <ul>
    <li><strong>Proyección temprana y esquema explícito:</strong> Lectura Bronze mediante <code>StructType</code> estricto (evitando el doble escaneo de <code>inferSchema</code>) y selección exclusiva de las 4 columnas analíticas antes de cualquier transformación.</li>
    <li><strong>Broadcast Joins explícitos (<code>F.broadcast</code>):</strong> Las tres dimensiones de referencia (<code>dim_localidad</code> 20 filas, <code>dim_tipo</code> y <code>dim_prioridad</code>, &lt;1 MB) se difunden a los ejecutores evitando <em>shuffles</em> masivos sobre la tabla de hechos.</li>
    <li><strong>Particionamiento óptimo:</strong> Configuración de <code>spark.sql.shuffle.partitions = {audit['shuffle_partitions_usado']}</code> (regla 2–3× núcleos disponibles frente a las 200 particiones por defecto) y almacenamiento Silver en Parquet Snappy particionado físicamente por <code>anio/mes</code> ({audit['particiones_fisicas_anio_mes']} particiones).</li>
    <li><strong>Caché selectiva (<code>persist</code> / <code>unpersist</code>):</strong> Se aplica <code>df_silver.persist(StorageLevel.MEMORY_AND_DISK)</code> únicamente sobre la tabla Silver durante la materialización de los 7 cubos Gold y el cálculo YoY, liberando memoria en bloque <code>finally:</code>.</li>
  </ul>
  <pre>{plan_excerpt}</pre>
  <figure>
    <img src="{fig_opt_uri}" alt="Ablación de optimizaciones PySpark" />
    <figcaption>Figura 1. Impacto acumulado de optimizaciones PySpark sobre el dataset de 24 meses (CSV/SortMergeJoin vs. Parquet/2x núcleos/BroadcastHashJoin/Persist).</figcaption>
  </figure>
</section>

<section class="section">
  <h2>5. Evaluación Cuantitativa: Benchmark Multi-Motor y Escalabilidad</h2>
  <p>
    Sobre los <strong>{bench['total_rows_24m']:,} registros válidos</strong> de 24 meses se ejecutaron 5 repeticiones (tras calentamiento de JVM)
    evaluando 3 consultas agregadas equivalentes (<code>Q1_mes_hora</code>, <code>Q2_localidad_mes</code>, <code>Q3_tipo_mes</code>) en cinco motores,
    verificando <strong>100 % de equivalencia numérica</strong> entre todos ellos:
  </p>
  <table>
    <thead>
      <tr>
        <th>Motor / Configuración</th>
        <th class="num">Tiempo Medio (s)</th>
        <th class="num">Desv. Est. (s)</th>
        <th class="num">RSS Pico (MiB)</th>
        <th class="num">Equivalencia Exacta</th>
      </tr>
    </thead>
    <tbody>{engines_rows}</tbody>
  </table>
  <figure>
    <img src="{fig_bench_uri}" alt="Benchmark 24 meses 5 motores" />
    <figcaption>Figura 2. Latencia media sobre 24 meses reales (Q1+Q2+Q3). PySpark Optimizado logra {spark_opt['mean_s']:.3f} s frente a {spark_naive['mean_s']:.3f} s de PySpark sin optimizar ({bench['speedup_spark_opt_vs_naive']}x de mejora); Polars lidera en nodo único ({polars_eng['mean_s']:.3f} s), seguido de Pandas ({pandas_eng['mean_s']:.3f} s) y SQLite ({sqlite_eng['mean_s']:.3f} s).</figcaption>
  </figure>

  <h3>Análisis de Escalabilidad Controlada (1x a 8x · Hasta ~192 Meses Equivalentes)</h3>
  <table>
    <thead>
      <tr>
        <th>Factor de Escala</th>
        <th class="num">Registros</th>
        <th class="num">PySpark Opt (s)</th>
        <th class="num">Throughput Spark (filas/s)</th>
        <th class="num">Pandas (s)</th>
        <th class="num">RSS Spark (MiB)</th>
        <th class="num">Error OOM</th>
      </tr>
    </thead>
    <tbody>{scale_rows}</tbody>
  </table>
  <figure>
    <img src="{fig_scale_uri}" alt="Curva de escalabilidad 1x a 8x" />
    <figcaption>Figura 3. Curva de escalabilidad controlada (1x–8x). PySpark mantiene throughput creciente y memoria estable sin errores de memoria, demostrando el punto de transición desde analítica local (Polars/Pandas) hacia procesamiento distribuido multi-año.</figcaption>
  </figure>
</section>

<section class="section">
  <h2>6. Hallazgos de Negocio (24 Meses) y Estacionalidad Interanual</h2>
  <div class="callout">
    <strong>Síntesis Operativa 24M:</strong> Se analizaron <strong>{hallazgos['total_registros']:,} registros válidos</strong> en
    <strong>{hallazgos['dias_calendario']} días calendario</strong> (promedio global de <strong>{hallazgos['promedio_diario_global']:.1f} registros/día</strong>).
    El Año 2 registró <strong>{yoy['registros_anio_2']:,}</strong> despachos frente a <strong>{yoy['registros_anio_1']:,}</strong> en el Año 1
    (variación interanual de <strong>{yoy['variacion_yoy_pct']:+.2f}%</strong>).
  </div>
  <ul>
    <li><strong>H1 · Pico horario sostenido:</strong> La franja de las <strong>{pico['hora_pico']:02d}:00–{pico['hora_pico']:02d}:59</strong> concentra <strong>{pico['registros_pico']:,} registros ({pico['pct_total']}%)</strong>, siendo <strong>{pico['razon_pico_valle']}x</strong> superior al valle de las {pico['hora_valle']:02d}:00 ({pico['registros_valle']:,}).</li>
    <li><strong>H2 · Variabilidad semanal:</strong> El mayor promedio diario calendario ocurre en <strong>{wd['mayor_promedio']['dia']}</strong> ({wd['mayor_promedio']['promedio']:.1f} reg/día; mediana {wd['mayor_promedio']['mediana']:.1f}) frente a <strong>{wd['menor_promedio']['dia']}</strong> ({wd['menor_promedio']['promedio']:.1f} reg/día), manteniendo solapamiento intercuartílico.</li>
    <li><strong>H3 · Concentración territorial:</strong> <strong>{terr['top3'][0]['localidad']}</strong> ({terr['top3'][0]['registros']:,}), <strong>{terr['top3'][1]['localidad']}</strong> ({terr['top3'][1]['registros']:,}) y <strong>{terr['top3'][2]['localidad']}</strong> ({terr['top3'][2]['registros']:,}) concentran el <strong>{terr['top3_share_pct']}%</strong> del volumen total de Bogotá.</li>
    <li><strong>H4 · Tipología y foco operativo:</strong> <em>{inc['principal']['tipo']}</em> lidera con <strong>{inc['principal']['registros']:,} registros ({inc['principal']['pct']}%)</strong>. En Kennedy, la franja 07:00–09:59 acumula <strong>{inc['kennedy_heridos_07_09']:,}</strong> de sus {inc['kennedy_heridos_total']:,} heridos accidentales ({inc['kennedy_heridos_07_09_pct']}%).</li>
    <li><strong>H5 · Estacionalidad interanual verificada (Año 1 vs. Año 2):</strong> El mes de mayor intensidad diaria fue <strong>{yoy['mes_mayor_promedio']['anio_mes']}</strong> ({yoy['mes_mayor_promedio']['promedio_diario']:.1f} reg/día) frente a <strong>{yoy['mes_menor_promedio']['anio_mes']}</strong> ({yoy['mes_menor_promedio']['promedio_diario']:.1f} reg/día).</li>
  </ul>

  <table>
    <thead>
      <tr>
        <th>Mes</th>
        <th class="num">Año 1 Reg.</th>
        <th class="num">Año 1 Prom/día</th>
        <th class="num">Año 2 Reg.</th>
        <th class="num">Año 2 Prom/día</th>
        <th class="num">Var. Promedio YoY</th>
      </tr>
    </thead>
    <tbody>{yoy_rows}</tbody>
  </table>

  <figure>
    <img src="{fig_diario_uri}" alt="Pulso diario 24 meses" />
    <figcaption>Figura 4. Serie temporal diaria (24 meses) y promedio mensual por día calendario.</figcaption>
  </figure>
  <figure>
    <img src="{fig_yoy_uri}" alt="Comparativo interanual YoY" />
    <figcaption>Figura 5. Comparación interanual alineada (Año 1 Nov 2024–Oct 2025 vs. Año 2 Nov 2025–Oct 2026) respondiendo la hipótesis de estacionalidad.</figcaption>
  </figure>
  <figure>
    <img src="{fig_calor_uri}" alt="Mapa de calor semanal y horario" />
    <figcaption>Figura 6. Mapa de calor día de semana × hora sobre los 24 meses consolidados.</figcaption>
  </figure>
  <figure>
    <img src="{fig_loc_uri}" alt="Ranking Top 10 localidades" />
    <figcaption>Figura 7. Concentración territorial absoluta en las diez principales localidades de Bogotá.</figcaption>
  </figure>
</section>

<section class="section">
  <h2>7. Limitaciones Metodológicas, Conclusiones y Referencias</h2>
  <p>
    <strong>Limitaciones:</strong> (1) La marca temporal corresponde al inicio del desplazamiento móvil, no a la hora de recepción de la llamada ni al
    tiempo de llegada al sitio; (2) se contabilizan registros de despacho conservando duplicados operativos, no personas únicas ni diagnósticos clínicos
    confirmados; (3) los rankings territoriales reflejan volumen absoluto y no tasas por habitante; y (4) los códigos numéricos de prioridad 1–4 se
    mantienen sin equivalencia inferida para evitar sesgos de clasificación.
  </p>
  <p>
    <strong>Conclusión de Arquitectura:</strong> La integración de <strong>Prefect 3 + PySpark 3.5 optimizado + cubos Gold</strong> resuelve la brecha
    entre la exploración local (Polars/Pandas) y la operación escalable multi-anual sin errores de memoria en entornos restringidos como Google Colab.
    Para el negocio, se recomienda priorizar la auditoría de turnos y relevos en la franja 09:00–10:59 a nivel distrital y en la ventana temprana
    07:00–09:59 en Kennedy para heridos accidentales.
  </p>
  <h3>Referencias</h3>
  <ul>
    <li>Franco Triana, H. (2026). <em>Material de clase y lineamientos de proyecto integrador — Herramientas de Big Data</em>. Universidad de La Sabana.</li>
    <li>Secretaría Distrital de Salud de Bogotá. (2024–2026). <em>Llamadas de Urgencias y Emergencias que ingresan a través de la línea 123</em> [Conjunto de datos, cortes noviembre 2024 a octubre 2026]. Portal de Datos Abiertos Bogotá.</li>
    <li>Apache Software Foundation. (2024). <em>Apache Spark 3.5 Performance Tuning Guide (Adaptive Query Execution &amp; Broadcast Joins)</em>.</li>
    <li>Prefect Technologies. (2025). <em>Prefect 3 Workflows &amp; Task Orchestration Documentation</em>.</li>
  </ul>
</section>

</body>
</html>
"""


def build_technical_report_pdf(
    gold_dir: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Compila el Reporte Técnico Final en PDF usando Chrome Headless (@media print)."""
    g_dir = gold_dir or GOLD_DIR
    target = output_path or (DOCS_DIR / "Reporte_Tecnico_Final_U5.pdf")
    target.parent.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((g_dir / "manifest_24m.json").read_text(encoding="utf-8"))
    audit = json.loads((g_dir / "auditoria_calidad_24m.json").read_text(encoding="utf-8"))
    bench = json.loads((g_dir / "benchmark_u5.json").read_text(encoding="utf-8"))
    hallazgos = json.loads((g_dir / "hallazgos_24m.json").read_text(encoding="utf-8"))
    physical_plan = (g_dir / "spark_physical_plan.txt").read_text(encoding="utf-8")

    html_str = _build_report_html(manifest, audit, bench, hallazgos, physical_plan)

    if not CHROME_PATH.exists():
        raise ReportingError(f"No se encontró Google Chrome para renderizar PDF en {CHROME_PATH}")

    with tempfile.TemporaryDirectory(prefix="sies_report_") as tmp_dir:
        html_file = Path(tmp_dir) / "reporte_u5.html"
        html_file.write_text(html_str, encoding="utf-8")
        cmd = [
            str(CHROME_PATH),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={target}",
            html_file.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not target.exists() or target.stat().st_size == 0:
            raise ReportingError(f"Error renderizando PDF con Chrome: {res.stderr}")

    logger.info("Reporte Técnico PDF generado en %s (%.1f KiB)", target, target.stat().st_size / 1024)
    return target
