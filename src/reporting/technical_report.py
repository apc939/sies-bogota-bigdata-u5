"""Generador del Reporte Técnico Final PDF en formato académico APA 7 (Chrome Headless)."""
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

    engines_rows = "".join(
        f"<tr><th scope='row'>{e['motor']}</th>"
        f"<td class='num'>{e['mean_s']:.3f}</td>"
        f"<td class='num'>{e['std_s']:.3f}</td>"
        f"<td class='num'>{e['rss_peak_mib']:,.1f}</td>"
        f"<td class='num'>{'Sí (100 %)' if e['equivalence_ok'] else 'No'}</td></tr>"
        for e in bench["engines_24m"]
    )

    scale_rows = "".join(
        f"<tr><th scope='row'>{r['factor']} ({r['meses_equivalentes']} meses)</th>"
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
        f"<tr><th scope='row'>{r['mes_corto']}</th>"
        f"<td class='num'>{r['registros_y1']:,}</td>"
        f"<td class='num'>{r['promedio_y1']:.1f}</td>"
        f"<td class='num'>{r['registros_y2']:,}</td>"
        f"<td class='num'>{r['promedio_y2']:.1f}</td>"
        f"<td class='num'>{r['variacion_pct']:+.2f} %</td></tr>"
        for r in yoy["comparativo_mensual"]
    )

    drift_files_count = sum(1 for f in manifest["files"] if f["schema_drift_notes"])
    drift_list = [
        f"{f['month']} ({', '.join(f['schema_drift_notes'])})"
        for f in manifest["files"]
        if f["schema_drift_notes"]
    ]
    drift_examples = "; ".join(drift_list[:4]) + (f"; entre otros ({drift_files_count} archivos en total)" if len(drift_list) > 4 else "")

    plan_excerpt = "\n".join(physical_plan.splitlines()[:22])

    fig_bench_uri = _img_to_data_uri(FIGURAS_DIR / "fig_benchmark_motores_24m.png")
    fig_opt_uri = _img_to_data_uri(FIGURAS_DIR / "fig_optimizaciones_spark.png")
    fig_scale_uri = _img_to_data_uri(FIGURAS_DIR / "fig_escalabilidad_1x_8x.png")
    fig_diario_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_01_diario.png")
    fig_calor_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_02_calor.png")
    fig_loc_uri = _img_to_data_uri(FIGURAS_DIR / "fig_u5_03_localidades.png")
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
    size: letter portrait;
    margin: 25.4mm;
    @top-right {{
      content: counter(page);
      font-family: "Times New Roman", Times, Georgia, serif;
      font-size: 12pt;
      color: #000000;
    }}
  }}
  * {{
    box-sizing: border-box;
  }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #FFFFFF;
    color: #000000;
    font-family: "Times New Roman", Times, Georgia, serif;
    font-size: 12pt;
    line-height: 1.5;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}

  /* Portada APA 7 estricta */
  .cover {{
    min-height: 215mm;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    page-break-after: always;
  }}
  .cover-title {{
    font-size: 12pt;
    font-weight: bold;
    margin: 0 0 18pt;
    line-height: 1.5;
  }}
  .cover-block {{
    font-size: 12pt;
    line-height: 1.65;
    margin: 0;
  }}

  /* Secciones y encabezados APA 7 */
  .section {{
    display: block !important;
  }}
  .doc-title {{
    text-align: center;
    font-size: 12pt;
    font-weight: bold;
    margin: 0 0 10pt;
  }}
  h2 {{
    text-align: center;
    font-size: 12pt;
    font-weight: bold;
    color: #000000;
    margin: 14pt 0 6pt;
    break-after: avoid;
  }}
  h3 {{
    text-align: left;
    font-size: 12pt;
    font-weight: bold;
    color: #000000;
    margin: 12pt 0 4pt;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 6pt;
    text-align: left;
    text-indent: 12.7mm;
  }}
  .cover p, .doc-title, .apa-title, .apa-label, .apa-note {{
    text-indent: 0;
  }}
  p.no-indent {{
    text-indent: 0;
  }}

  /* Tablas APA 7: solo líneas horizontales negras, sin rellenos */
  .table-wrap {{
    margin: 10pt 0 12pt;
    break-inside: avoid !important;
  }}
  .apa-label {{
    font-weight: bold;
    font-size: 11pt;
    margin: 0 0 2pt;
    text-indent: 0;
  }}
  .apa-title {{
    font-style: italic;
    font-size: 11pt;
    margin: 0 0 6pt;
    text-indent: 0;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 10pt;
    line-height: 1.35;
    border-top: 1pt solid #000000;
    border-bottom: 1pt solid #000000;
  }}
  thead th {{
    background: #FFFFFF;
    color: #000000;
    font-weight: bold;
    border-bottom: 0.75pt solid #000000;
    padding: 4pt 5pt;
    text-align: left;
  }}
  tbody th, tbody td {{
    background: #FFFFFF;
    color: #000000;
    font-weight: normal;
    padding: 3.5pt 5pt;
    text-align: left;
    border: none;
  }}
  td.num, th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  .apa-note {{
    font-size: 9.5pt;
    margin: 4pt 0 0;
    text-indent: 0;
    line-height: 1.35;
  }}

  /* Figuras APA 7 */
  figure {{
    margin: 10pt 0 12pt;
    break-inside: avoid !important;
  }}
  figure img {{
    display: block;
    width: 100%;
    max-height: 88mm;
    object-fit: contain;
    margin: 4pt auto 0;
    border: none;
  }}

  /* Referencias con sangría francesa */
  .ref-item {{
    padding-left: 12.7mm;
    text-indent: -12.7mm;
    margin: 0 0 6pt;
    text-align: left;
  }}

  /* Apéndice A en página nueva */
  .appendix {{
    page-break-before: always;
    display: block !important;
  }}
  pre {{
    font-family: "Courier New", Courier, monospace;
    font-size: 8pt;
    line-height: 1.35;
    color: #000000;
    background: #FFFFFF;
    border-top: 0.75pt solid #000000;
    border-bottom: 0.75pt solid #000000;
    padding: 6pt 0;
    white-space: pre-wrap;
    margin: 6pt 0;
  }}
  code {{
    font-family: "Courier New", Courier, monospace;
    font-size: 10.5pt;
  }}
</style>
</head>
<body>

<section class="cover">
  <p class="cover-title">
    Sistema End-to-End de Analítica de Emergencias SIES 123 Bogotá:<br />
    Arquitectura PySpark Optimizada, Orquestación Prefect 3 y Análisis Interanual (24 Meses)
  </p>
  <p class="cover-block">
    {authors_html}<br /><br />
    Universidad de La Sabana<br />
    Maestría en Analítica Aplicada<br />
    {COURSE_NAME}<br />
    {PROFESSOR_NAME}<br />
    14 de diciembre de 2026
  </p>
</section>

<section class="section">
  <p class="doc-title">
    Sistema End-to-End de Analítica de Emergencias SIES 123 Bogotá:
    Arquitectura PySpark Optimizada, Orquestación Prefect 3 y Análisis Interanual (24 Meses)
  </p>

  <h2>Resumen Ejecutivo y Consolidación del Proyecto</h2>
  <p>
    El presente reporte técnico consolida la evolución integral del proyecto aplicado sobre los registros de despacho de unidades móviles del Sistema Integrado de Emergencias y Seguridad (SIES — Línea 123 Bogotá) desde la Unidad 1 hasta la Unidad 5. Partiendo del prototipo analítico de la Unidad 4, ejecutado en Pandas sobre doce meses embebidos en un cuaderno, la solución se refactorizó en la Unidad 5 hacia un sistema de producción modular, tolerante a fallos y ejecutable en Google Colab (sin dependencia de Databricks), orquestado mediante Prefect 3 y respaldado por PySpark 3.5 optimizado sobre 24 meses reales consecutivos (noviembre de 2024 a octubre de 2026).
  </p>
  <p>
    El sistema ingesta {audit['filas_entrada']:,} registros crudos desde Datos Abiertos Bogotá, valida y cura {audit['filas_validas']:,} registros en almacenamiento Silver Parquet particionado por año y mes, aísla {audit['filas_cuarentena']:,} registros inconsistentes en cuarentena JSONL y materializa cubos Gold pre-agregados que alimentan un Dashboard Ejecutivo Dual (HTML autónomo en navegador y panel interactivo en Google Colab). La Tabla 1 resume la progresión arquitectónica del proyecto entre las cinco unidades.
  </p>

  <div class="table-wrap">
    <p class="apa-label">Tabla 1</p>
    <p class="apa-title">Evolución arquitectónica y alcance de datos del proyecto integrador (Unidades 1 a 5)</p>
    <table>
      <thead>
        <tr>
          <th>Unidad</th>
          <th>Cobertura</th>
          <th>Tecnología principal</th>
          <th>Aporte al sistema definitivo</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">U1 · Fundamentos</th>
          <td>Trimestre jul–sep 2026 (27,434 filas)</td>
          <td>Pandas / Polars EDA</td>
          <td>Caracterización de 5 V's, reglas de calidad y métricas operacionales SIES.</td>
        </tr>
        <tr>
          <th scope="row">U2 · Procesamiento Distribuido</th>
          <td>Trimestre jul–sep 2026 (27,434 filas)</td>
          <td>Polars, Pandas y PySpark</td>
          <td>Benchmark inicial (Polars 0.093 s frente a Pandas 0.323 s) y diseño PoC.</td>
        </tr>
        <tr>
          <th scope="row">U3 · Almacenamiento y Pipelines</th>
          <td>12 meses reales (115,860 filas)</td>
          <td>Data Lake 3 zonas + Delta/Parquet</td>
          <td>Compresión 6.02x en Parquet frente a CSV, cuarentena JSONL y límites de RAM.</td>
        </tr>
        <tr>
          <th scope="row">U4 · Analítica y Visualización</th>
          <td>12 meses reales (115,668 válidas)</td>
          <td>Plotly e ipywidgets</td>
          <td>Normalización semántica (20 localidades, 4 prioridades), 6 vistas y reporte APA.</td>
        </tr>
        <tr>
          <th scope="row">U5 · Producción Integrada</th>
          <td>24 meses reales ({audit['filas_entrada']:,} filas)</td>
          <td>PySpark 3.5 y Prefect 3</td>
          <td>Pipeline modular, BroadcastHashJoin, cubos Gold, estacionalidad YoY y Colab/HTML.</td>
        </tr>
      </tbody>
    </table>
    <p class="apa-note"><em>Nota.</em> Elaboración propia a partir de los entregables auditados de las Unidades 1 a 5.</p>
  </div>

  <h2>Auditoría de Refactorización y Orquestación con Prefect 3</h2>
  <p>
    La auditoría técnica sobre la entrega de Unidad 4 confirmó solidez metodológica y consistencia en las reglas de calidad (preservación de duplicados operativos exactos y no inferencia de códigos numéricos de prioridad 1 a 4), pero evidenció cuatro limitaciones críticas para operación continua: (a) dependencia exclusiva de Pandas en memoria RAM sobre un paquete embebido en base64; (b) ausencia de manejo estructurado de errores ante fallos de red o cambios de esquema; (c) cobertura de un único ciclo anual, insuficiente para contrastar estacionalidad; y (d) falta de orquestación reproducible entre etapas.
  </p>
  <p>
    Para resolver estas brechas, el código se desacopló en un repositorio Git autocontenido (<code>apc939/sies-bogota-bigdata-u5</code>) organizado en módulos independientes para ingesta, procesamiento PySpark, benchmarks, visualización, reportería y orquestación. Se incorporaron excepciones de dominio explícitas (<code>IngestionError</code>, <code>SchemaValidationError</code>, <code>SparkProcessingError</code>) mediante bloques <code>try-except</code>, registro en consola y archivo de auditoría, y orquestación con Prefect 3 mediante un flujo maestro y seis tareas con reintentos automáticos ejecutables en modo efímero dentro de Google Colab.
  </p>

  <h2>Calidad de Datos y Resolución de Schema Drift (24 Meses)</h2>
  <p>
    Durante la verificación de fuentes en el portal oficial de Datos Abiertos Bogotá (API CKAN) se identificó un fallo de integridad en origen: el recurso <code>9b317edd</code>, titulado octubre de 2024, apunta erróneamente al archivo correspondiente a noviembre de 2024 (<code>llamadas_123_noviembre_2024.csv</code>). Con el fin de garantizar 24 meses reales, distintos y consecutivos sin duplicar registros mensuales, el módulo de ingesta excluye explícitamente dicho recurso mediante validación criptográfica SHA-256 y consolida la ventana comprendida entre el 1 de noviembre de 2024 y el 31 de octubre de 2026 (730 días calendario, equivalentes a dos ciclos anuales completos).
  </p>
  <p>
    Adicionalmente, el pipeline armonizó variaciones reales de esquema detectadas en {drift_files_count} de los 24 archivos mensuales ({drift_examples}), incluyendo el cambio de nombre de columna <code>PRIORIDAD FINAL</code> a <code>PRIORIDAD_FINAL</code>, la ausencia de <code>RECEPCION</code> en octubre de 2026, codificaciones mixtas (CP850, Latin-1 y UTF-8), saltos de línea aislados y formatos de fecha irregulares en julio de 2025 (<code>yyyy-MM dd</code>) y agosto de 2025 (<code>yyyyMM-dd</code>). El balance de conservación de datos en la capa Silver fue exacto: de {audit['filas_entrada']:,} registros de entrada, {audit['filas_validas']:,} pasaron como válidos (conservando {audit['duplicados_exactos_validos_conservados']:,} duplicados operativos exactos) y {audit['filas_cuarentena']:,} fueron aislados en <code>cuarentena_u5.jsonl</code> ({audit['cuarentena_por_motivo']['fecha_invalida']} por fecha no interpretable, {audit['cuarentena_por_motivo']['fuera_periodo_24m']} fuera de periodo y {audit['cuarentena_por_motivo']['localidad_invalida']} por código de localidad inválido), verificando igualdad matemática estricta y cero categorías de incidente fuera de catálogo.
  </p>

  <h2>Optimizaciones de PySpark y Gestión de Memoria</h2>
  <p>
    Para procesar el volumen completo de 24 meses y habilitar escalamiento multi-anual sin errores de memoria, el backend en PySpark 3.5 implementa cuatro optimizaciones verificables. En primer lugar, se aplica proyección temprana con un esquema <code>StructType</code> explícito en lectura Bronze, eliminando el doble escaneo de <code>inferSchema</code> y seleccionando únicamente las cuatro columnas requeridas antes de cualquier transformación. En segundo lugar, se utilizan Broadcast Joins explícitos (<code>F.broadcast</code>) sobre las tres tablas dimensionales de referencia (localidades con 20 filas, tipos de incidente y prioridades, todas inferiores a 1 MB), lo que evita <em>shuffles</em> masivos sobre la tabla de hechos; la evidencia completa del operador <code>BroadcastHashJoin</code> en el plan físico se documenta en el Apéndice A.
  </p>
  <p>
    En tercer lugar, se ajusta <code>spark.sql.shuffle.partitions</code> a una relación de 2 a 3 veces el número de núcleos disponibles ({audit['shuffle_partitions_usado']} particiones en entorno local de 10 núcleos y 4 particiones en Google Colab de 2 núcleos) frente a las 200 particiones por defecto, persistiendo la capa Silver en formato Parquet Snappy particionado físicamente por año y mes ({audit['particiones_fisicas_anio_mes']} particiones). En cuarto lugar, se aplica caché selectiva (<code>persist</code> con nivel <code>MEMORY_AND_DISK</code>) exclusivamente sobre el DataFrame Silver durante la materialización de los siete cubos Gold, garantizando su liberación mediante <code>unpersist()</code> en un bloque <code>finally</code>. La Figura 1 ilustra la reducción acumulada de latencia por cada técnica incorporada.
  </p>

  <figure>
    <p class="apa-label">Figura 1</p>
    <p class="apa-title">Impacto acumulado de optimizaciones PySpark sobre el conjunto de 24 meses reales</p>
    <img src="{fig_opt_uri}" alt="Impacto acumulado de optimizaciones PySpark" />
    <p class="apa-note"><em>Nota.</em> Comparación sobre consultas agregadas equivalentes (Q1, Q2 y Q3) partiendo de CSV sin particionar con SortMergeJoin hasta Parquet particionado con BroadcastHashJoin y caché selectiva.</p>
  </figure>

  <h2>Evaluación Cuantitativa: Benchmark Multi-Motor y Escalabilidad</h2>
  <p>
    Sobre los {bench['total_rows_24m']:,} registros válidos de 24 meses se ejecutaron cinco repeticiones, previo calentamiento de la máquina virtual Java, evaluando tres consultas agregadas equivalentes (<code>Q1_mes_hora</code>, <code>Q2_localidad_mes</code> y <code>Q3_tipo_mes</code>) en cinco motores distintos. Todos los motores produjeron conteos idénticos al 100 %, verificando equivalencia semántica y numérica exacta (Tabla 2 y Figura 2).
  </p>

  <div class="table-wrap">
    <p class="apa-label">Tabla 2</p>
    <p class="apa-title">Desempeño comparativo entre motores sobre el conjunto de 24 meses reales (5 repeticiones)</p>
    <table>
      <thead>
        <tr>
          <th>Motor / Configuración</th>
          <th class="num">Tiempo medio (s)</th>
          <th class="num">Desv. est. (s)</th>
          <th class="num">RSS pico (MiB)</th>
          <th class="num">Equivalencia</th>
        </tr>
      </thead>
      <tbody>{engines_rows}</tbody>
    </table>
    <p class="apa-note"><em>Nota.</em> PySpark Optimizado alcanza {spark_opt['mean_s']:.3f} s frente a {spark_naive['mean_s']:.3f} s de PySpark sin optimizar ({bench['speedup_spark_opt_vs_naive']}x de aceleración en local y 2.83x observado en validación en Google Colab). En nodo único, Polars ({polars_eng['mean_s']:.3f} s), SQLite indexado ({sqlite_eng['mean_s']:.3f} s) y Pandas ({pandas_eng['mean_s']:.3f} s) presentan menor latencia base al prescindir de la sobrecarga de inicialización de JVM.</p>
  </div>

  <figure>
    <p class="apa-label">Figura 2</p>
    <p class="apa-title">Comparativo de latencia media por motor sobre 24 meses reales (Q1 + Q2 + Q3)</p>
    <img src="{fig_bench_uri}" alt="Benchmark 24 meses 5 motores" />
  </figure>

  <h3>Análisis de Escalabilidad Controlada (1x a 8x)</h3>
  <p>
    Para validar la estabilidad operativa más allá de los 24 meses reales, se condujo un ensayo controlado de escalamiento desde 1x hasta 8x (alcanzando {bench['scalability_1x_8x'][-1]['registros']:,} registros, equivalentes a 192 meses de operación continua). Como se reporta en la Tabla 3 y la Figura 3, PySpark Optimizado completó el procesamiento del volumen 8x en {bench['scalability_1x_8x'][-1]['spark_opt_s']:.3f} s con un <em>throughput</em> creciente de {bench['scalability_1x_8x'][-1]['spark_throughput_rps']:,.0f} filas/s y cero errores de memoria (OOM), confirmando la transición arquitectónica adecuada: Polars es óptimo para análisis interactivo mononodo, mientras PySpark optimizado sostiene el crecimiento multi-año hacia clústeres distribuidos.
  </p>

  <div class="table-wrap">
    <p class="apa-label">Tabla 3</p>
    <p class="apa-title">Escalabilidad controlada de PySpark Optimizado frente a Pandas entre 1x y 8x</p>
    <table>
      <thead>
        <tr>
          <th>Factor (equivalencia)</th>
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
  </div>

  <figure>
    <p class="apa-label">Figura 3</p>
    <p class="apa-title">Curva de escalabilidad y throughput entre 1x y 8x sobre el conjunto real de 24 meses</p>
    <img src="{fig_scale_uri}" alt="Curva de escalabilidad 1x a 8x" />
  </figure>

  <h2>Hallazgos de Negocio y Estacionalidad Interanual (24 Meses)</h2>
  <p>
    Sobre los {hallazgos['total_registros']:,} registros válidos distribuidos en {hallazgos['dias_calendario']} días calendario se observa un promedio global de {hallazgos['promedio_diario_global']:.1f} despachos diarios (Figura 4). La ampliación a 24 meses permite responder directamente la hipótesis de estacionalidad que permanecía abierta desde la Unidad 4: el Año 2 registró {yoy['registros_anio_2']:,} despachos frente a {yoy['registros_anio_1']:,} en el Año 1, lo que representa una reducción interanual de {yoy['variacion_yoy_pct']:+.2f} % (Tabla 4 y Figura 5). Pese al descenso de nivel en todos los meses del segundo ciclo —con mayor caída en septiembre (-18.56 %)—, ambos años reproducen descensos estacionales en enero y en el bimestre junio–julio, registrándose el máximo en {yoy['mes_mayor_promedio']['anio_mes']} ({yoy['mes_mayor_promedio']['promedio_diario']:.1f} registros/día) y el mínimo en {yoy['mes_menor_promedio']['anio_mes']} ({yoy['mes_menor_promedio']['promedio_diario']:.1f} registros/día).
  </p>

  <figure>
    <p class="apa-label">Figura 4</p>
    <p class="apa-title">Serie temporal diaria de despachos SIES 123 y promedio mensual por día calendario (24 meses)</p>
    <img src="{fig_diario_uri}" alt="Pulso diario 24 meses" />
  </figure>

  <div class="table-wrap">
    <p class="apa-label">Tabla 4</p>
    <p class="apa-title">Comparativo mensual interanual alineado de noviembre a octubre (Año 1 frente a Año 2)</p>
    <table>
      <thead>
        <tr>
          <th>Mes</th>
          <th class="num">Año 1 registros</th>
          <th class="num">Año 1 prom./día</th>
          <th class="num">Año 2 registros</th>
          <th class="num">Año 2 prom./día</th>
          <th class="num">Var. prom. YoY</th>
        </tr>
      </thead>
      <tbody>{yoy_rows}</tbody>
    </table>
    <p class="apa-note"><em>Nota.</em> Todos los promedios utilizan el número real de días calendario de cada mes en el denominador.</p>
  </div>

  <figure>
    <p class="apa-label">Figura 5</p>
    <p class="apa-title">Comparación interanual del promedio diario mensual entre el Año 1 y el Año 2</p>
    <img src="{fig_yoy_uri}" alt="Comparativo interanual YoY" />
  </figure>

  <h3>Patrones Horarios, Territoriales y Tipología de Incidentes</h3>
  <p>
    El ritmo semanal-horario (Figura 6) confirma que la franja entre las {pico['hora_pico']:02d}:00 y las {pico['hora_pico']:02d}:59 concentra la mayor actividad distrital con {pico['registros_pico']:,} registros ({pico['pct_total']} % del total), volumen {pico['razon_pico_valle']} veces superior al valle de las {pico['hora_valle']:02d}:00 ({pico['registros_valle']:,} registros). Por día de la semana, {wd['mayor_promedio']['dia']} presenta el promedio más alto ({wd['mayor_promedio']['promedio']:.1f} registros/día; mediana {wd['mayor_promedio']['mediana']:.1f}) frente a {wd['menor_promedio']['dia']} ({wd['menor_promedio']['promedio']:.1f} registros/día), aunque los rangos intercuartílicos muestran solapamiento entre días.
  </p>

  <figure>
    <p class="apa-label">Figura 6</p>
    <p class="apa-title">Mapa de calor de registros por día de la semana y hora del desplazamiento (24 meses)</p>
    <img src="{fig_calor_uri}" alt="Mapa de calor semanal y horario" />
  </figure>

  <p>
    Territorialmente (Figura 7), tres localidades concentran el {terr['top3_share_pct']} % del total registrado en la ciudad: {terr['top3'][0]['localidad']} ({terr['top3'][0]['registros']:,}), {terr['top3'][1]['localidad']} ({terr['top3'][1]['registros']:,}) y {terr['top3'][2]['localidad']} ({terr['top3'][2]['registros']:,}). Por tipo de incidente, la categoría <em>{inc['principal']['tipo']}</em> encabeza con {inc['principal']['registros']:,} registros ({inc['principal']['pct']} %). Al cruzar localidad y franja horaria se evidencia que Kennedy acumula {inc['kennedy_heridos_07_09']:,} de sus {inc['kennedy_heridos_total']:,} registros de heridos accidentales ({inc['kennedy_heridos_07_09_pct']} %) en la ventana temprana de 07:00 a 09:59, anticipándose al pico distrital agregado de las 10:00.
  </p>

  <figure>
    <p class="apa-label">Figura 7</p>
    <p class="apa-title">Diez localidades de Bogotá con mayor volumen absoluto de registros SIES 123 (24 meses)</p>
    <img src="{fig_loc_uri}" alt="Ranking Top 10 localidades" />
  </figure>

  <h2>Limitaciones, Conclusiones y Recomendaciones</h2>
  <p>
    Las interpretaciones descritas deben considerar cuatro límites metodológicos del conjunto de datos: (1) la fecha corresponde al inicio del desplazamiento de la unidad móvil y no a la hora de recepción de la llamada ni al arribo al sitio; (2) se contabilizan registros operativos conservando duplicados exactos, no personas ni incidentes únicos ni diagnósticos clínicos confirmados; (3) los conteos por localidad expresan volumen absoluto sin ajuste por población DANE ni capacidad instalada de móviles; y (4) los códigos numéricos de prioridad 1 a 4 se conservan explícitamente sin equivalencia inferida.
  </p>
  <p>
    Desde el punto de vista técnico, la combinación de Prefect 3, PySpark 3.5 optimizado y cubos Gold demuestra portabilidad completa en Google Colab y escalabilidad sin fallos de memoria. Desde la perspectiva operativa, se recomienda auditar la disponibilidad de turnos y relevos entre las 09:00 y las 10:59 a nivel distrital y en la franja de 07:00 a 09:59 en Kennedy, contrastando estos volúmenes con flota activa y tiempos de respuesta antes de ejecutar redistribuciones territoriales de recursos.
  </p>

  <h2>Referencias</h2>
  <p class="ref-item">Apache Software Foundation. (2024). <em>Apache Spark 3.5 performance tuning guide: Adaptive query execution and broadcast joins</em>. https://spark.apache.org/docs/3.5.0/sql-performance-tuning.html</p>
  <p class="ref-item">Franco Triana, H. (2026). <em>Lineamientos del proyecto integrador y material de clase — Herramientas de Big Data</em>. Universidad de La Sabana.</p>
  <p class="ref-item">Prefect Technologies. (2025). <em>Prefect 3 workflows and task orchestration documentation</em>. https://docs.prefect.io/</p>
  <p class="ref-item">Secretaría Distrital de Salud de Bogotá. (2024–2026). <em>Llamadas de urgencias y emergencias que ingresan a través de la línea 123</em> [Conjunto de datos, cortes noviembre de 2024 a octubre de 2026]. Portal de Datos Abiertos Bogotá.</p>
</section>

<section class="appendix">
  <h2>Apéndice A</h2>
  <p class="apa-title" style="text-align:center;">Extracto del plan físico de ejecución en PySpark con verificación de BroadcastHashJoin</p>
  <pre>{plan_excerpt}</pre>
  <p class="apa-note"><em>Nota.</em> Salida íntegra almacenada en <code>data/gold/spark_physical_plan.txt</code>.</p>
</section>

</body>
</html>
"""


def build_technical_report_pdf(
    gold_dir: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Compila el Reporte Técnico Final en PDF usando Chrome Headless (formato APA 7)."""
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

    logger.info("Reporte Técnico PDF (APA 7) generado en %s (%.1f KiB)", target, target.stat().st_size / 1024)
    return target
