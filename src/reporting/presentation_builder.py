"""Generador de la Presentación Ejecutiva editable (.pptx) en estructura 4/4/4 min."""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from src.config import AUTHORS, COURSE_NAME, FIGURAS_DIR, GOLD_DIR, INSTITUTION, PRESENTACION_DIR, PROFESSOR_NAME
from src.exceptions import get_logger

logger = get_logger(__name__)

C_BG = RGBColor(0xFA, 0xF8, 0xF4)
C_INK = RGBColor(0x18, 0x24, 0x33)
C_MUTED = RGBColor(0x52, 0x64, 0x78)
C_BURGUNDY = RGBColor(0x8C, 0x24, 0x38)
C_TEAL = RGBColor(0x0F, 0x76, 0x6E)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_BORDER = RGBColor(0xDC, 0xD6, 0xCC)


def _set_bg(slide, color=C_BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, kicker: str, title: str, block_badge: str):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_BURGUNDY
    bar.line.fill.background()

    tb_k = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(8.8), Inches(0.32))
    p_k = tb_k.text_frame.paragraphs[0]
    p_k.text = kicker.upper()
    p_k.font.size = Pt(11)
    p_k.font.bold = True
    p_k.font.color.rgb = C_TEAL

    tb_b = slide.shapes.add_textbox(Inches(9.6), Inches(0.25), Inches(3.1), Inches(0.35))
    p_b = tb_b.text_frame.paragraphs[0]
    p_b.text = block_badge
    p_b.font.size = Pt(11)
    p_b.font.bold = True
    p_b.font.color.rgb = C_BURGUNDY

    tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.58), Inches(12.1), Inches(0.65))
    p_t = tb_t.text_frame.paragraphs[0]
    p_t.text = title
    p_t.font.size = Pt(24)
    p_t.font.bold = True
    p_t.font.color.rgb = C_INK


def _add_bullets(slide, left: float, top: float, width: float, height: float, items: list[str], font_size: int = 15):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for i, text in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"• {text}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = C_INK
        p.space_after = Pt(10)


def _add_card(slide, left: float, top: float, width: float, height: float, value: str, label: str, accent=C_TEAL):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = C_WHITE
    card.line.color.rgb = C_BORDER

    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.08))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.18), Inches(top + 0.2), Inches(width - 0.36), Inches(height - 0.3))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = value
    p1.font.size = Pt(26)
    p1.font.bold = True
    p1.font.color.rgb = C_INK
    p2 = tf.add_paragraph()
    p2.text = label
    p2.font.size = Pt(12)
    p2.font.color.rgb = C_MUTED


def _add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def build_executive_presentation(
    gold_dir: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Genera presentación 16:9 de 13 diapositivas alineada a la rúbrica 4/4/4 min."""
    g_dir = gold_dir or GOLD_DIR
    target = output_path or (PRESENTACION_DIR / "Sustentacion_Ejecutiva_U5.pptx")
    target.parent.mkdir(parents=True, exist_ok=True)

    audit = json.loads((g_dir / "auditoria_calidad_24m.json").read_text(encoding="utf-8"))
    bench = json.loads((g_dir / "benchmark_u5.json").read_text(encoding="utf-8"))
    hallazgos = json.loads((g_dir / "hallazgos_24m.json").read_text(encoding="utf-8"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    yoy = hallazgos["mensual_yoy"]
    pico = hallazgos["pico_horario"]
    terr = hallazgos["territorial"]
    inc = hallazgos["incidentes"]

    # Slide 1: Portada
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1)
    bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.32), Inches(7.5))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_BURGUNDY
    bar.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.1), Inches(11.4), Inches(5.4))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = f"{INSTITUTION} · {COURSE_NAME}"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = C_TEAL
    p2 = tf.add_paragraph()
    p2.text = "\nSIES 123 Bogotá: Pipeline End-to-End de Producción (24 Meses)"
    p2.font.size = Pt(34)
    p2.font.bold = True
    p2.font.color.rgb = C_INK
    p3 = tf.add_paragraph()
    p3.text = "\nPySpark 3.5 Optimizado + Prefect 3 + Dashboard Ejecutivo Dual (Google Colab & HTML)"
    p3.font.size = Pt(18)
    p3.font.color.rgb = C_MUTED
    p4 = tf.add_paragraph()
    p4.text = "\n\nEquipo: " + " · ".join(AUTHORS) + f"\nDocente: {PROFESSOR_NAME} | Sustentación Ejecutiva (Máx. 12 min)"
    p4.font.size = Pt(13)
    p4.font.color.rgb = C_INK
    _add_notes(s1, "0:00–0:30 · Presentación rápida del caso SIES 123 Bogotá y alcance de 24 meses reales (2024-11 a 2026-10).")

    # --- BLOQUE 1: DEMO DASHBOARD (Slides 2-4, 4 min) ---
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2)
    _add_header(s2, "Bloque 1 · Demo del Dashboard", "De prototipo Pandas (12M) a Sistema Dual sobre Cubos Gold (24M)", "0:30 – 4:00 min")
    _add_card(s2, 0.6, 1.5, 2.85, 1.45, f"{audit['filas_entrada']:,}", "Registros reales (24 meses)", C_BURGUNDY)
    _add_card(s2, 3.65, 1.5, 2.85, 1.45, f"{audit['filas_validas']:,}", "Válidos en Silver Parquet", C_TEAL)
    _add_card(s2, 6.7, 1.5, 2.85, 1.45, f"{hallazgos['promedio_diario_global']:.1f}", "Promedio diario (730 días)", C_INK)
    _add_card(s2, 9.75, 1.5, 2.95, 1.45, f"{yoy['variacion_yoy_pct']:+.2f}%", "Variación YoY (Año 2 vs 1)", C_TEAL)
    _add_bullets(s2, 0.6, 3.3, 12.0, 3.6, [
        "El navegador y Google Colab NO leen archivos CSV crudos: consumen exclusivamente data/gold/dashboard_cube.json pre-agregado por PySpark.",
        "4 filtros sincronizados en tiempo real: Ciclo (24M / Año 1 / Año 2), Localidad (20 oficiales), Tipo de incidente y Prioridad.",
        "7 visualizaciones Plotly reactivas + tabla mensual accesible y exportación CSV instantánea de la selección activa.",
        "Preservación rigurosa del dominio: códigos numéricos 1–4 sin inferir y estados vacíos explicados explícitamente.",
    ])
    _add_notes(s2, "Explicar cómo el dashboard consume cubos Gold de PySpark antes de pasar a la demo en vivo en navegador.")

    s3 = prs.slides.add_slide(blank)
    _set_bg(s3)
    _add_header(s3, "Bloque 1 · Demo del Dashboard", "Vista Temporal 24M y Mapa de Calor Semanal-Horario", "Demo en vivo")
    s3.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_01_diario.png"), Inches(0.55), Inches(1.5), width=Inches(6.05))
    s3.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_02_calor.png"), Inches(6.75), Inches(1.5), width=Inches(6.05))
    _add_bullets(s3, 0.6, 5.2, 12.1, 1.8, [
        f"Demo paso 1: Mostrar el pulso completo de 730 días calendario y el pico sostenido a las {pico['hora_pico']:02d}:00 h ({pico['razon_pico_valle']}x vs. valle {pico['hora_valle']:02d}:00 h).",
        "Demo paso 2: Filtrar Año 1 vs. Año 2 para validar estabilidad del ritmo semanal-horario sin perder denominadores calendario.",
    ], font_size=14)
    _add_notes(s3, "Mostrar en vivo el Dashboard HTML: cambiar filtro de Ciclo y hacer hover sobre las 10:00 h.")

    s4 = prs.slides.add_slide(blank)
    _set_bg(s4)
    _add_header(s4, "Bloque 1 · Demo del Dashboard", "Focalización Territorial y Composición de Incidentes", "Demo en vivo")
    s4.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_03_localidades.png"), Inches(0.55), Inches(1.5), width=Inches(6.05))
    s4.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_04_tipos.png"), Inches(6.75), Inches(1.5), width=Inches(6.05))
    _add_bullets(s4, 0.6, 5.2, 12.1, 1.8, [
        f"Demo paso 3: Filtrar Localidad = Kennedy + Tipo = Heridos accidentales ({inc['kennedy_heridos_total']:,} registros en 24M; pico temprano 07:00–09:59).",
        "Demo paso 4: Mostrar estado vacío controlado y botón Restablecer + descarga CSV de la tabla mensual filtrada.",
    ], font_size=14)
    _add_notes(s4, "Ejecutar el filtro cruzado Kennedy + Heridos accidentales en vivo y pulsar Restablecer antes de pasar al Bloque 2.")

    # --- BLOQUE 2: ARQUITECTURA TÉCNICA Y OPTIMIZACIONES (Slides 5-9, 4 min) ---
    s5 = prs.slides.add_slide(blank)
    _set_bg(s5)
    _add_header(s5, "Bloque 2 · Arquitectura Técnica", "Evolución End-to-End: De U4 Monolítico a Prefect 3 + PySpark", "4:00 – 8:00 min")
    _add_bullets(s5, 0.6, 1.5, 12.0, 5.2, [
        "Auditoría U4 -> U5: Se reemplazó el ZIP base64 y Pandas en RAM por un repositorio GitHub modular ejecutable 100 % en Google Colab.",
        "Orquestación Prefect 3 (@flow / @task): 6 tareas encadenadas con reintentos automáticos, logging estructurado y excepciones de dominio (try-except).",
        "Data Lake en 3 zonas: Raw/Staging (24 CSV armonizados) -> Silver (Parquet Snappy particionado anio/mes + Cuarentena JSONL) -> Gold (7 cubos).",
        "Resolución de Schema Drift real en CKAN: PRIORIDAD FINAL -> PRIORIDAD_FINAL, ausencia de RECEPCION en 2026-10 y encodings CP850/Latin-1/UTF-8.",
        "Auditoría de integridad CKAN: Detección y exclusión por SHA-256 del recurso 9b317edd ('Octubre 2024' duplicado de noviembre 2024).",
    ], font_size=15)
    _add_notes(s5, "4:00–5:00 · Explicar la arquitectura modular, Prefect 3 y los problemas reales de schema drift encontrados en 24 meses.")

    s6 = prs.slides.add_slide(blank)
    _set_bg(s6)
    _add_header(s6, "Bloque 2 · Optimizaciones PySpark", "4 Técnicas Clave de Rendimiento y Memoria en Spark 3.5", "Evidencia técnica")
    _add_card(s6, 0.6, 1.5, 5.9, 2.3, "BroadcastHashJoin", "F.broadcast() sobre dim_localidad (20), dim_tipo y dim_prioridad (<1 MB). Evita shuffle de la tabla de hechos.", C_TEAL)
    _add_card(s6, 6.8, 1.5, 5.9, 2.3, f"{audit['shuffle_partitions_usado']} Particiones", "Regla 2–3x núcleos disponibles (vs. 200 por defecto) + Parquet físico particionado en 24 carpetas anio/mes.", C_BURGUNDY)
    _add_card(s6, 0.6, 4.15, 5.9, 2.3, "Proyección Temprana", "StructType explícito en lectura y selección exclusiva de 4 columnas antes de joins y agregaciones.", C_INK)
    _add_card(s6, 6.8, 4.15, 5.9, 2.3, ".persist() Selectivo", "StorageLevel.MEMORY_AND_DISK únicamente en df_silver reutilizado en 7 cubos Gold, con .unpersist() garantizado en finally.", C_TEAL)
    _add_notes(s6, "5:00–6:00 · Detallar por qué se eligió cada optimización y mostrar que BroadcastHashJoin aparece en el plan físico.")

    s7 = prs.slides.add_slide(blank)
    _set_bg(s7)
    _add_header(s7, "Bloque 2 · Evidencia Cuantitativa", "Ablación de Optimizaciones PySpark (24 Meses Reales)", "Benchmark interno")
    s7.shapes.add_picture(str(FIGURAS_DIR / "fig_optimizaciones_spark.png"), Inches(0.8), Inches(1.45), width=Inches(11.7))
    _add_bullets(s7, 0.8, 5.75, 11.7, 1.3, [
        f"Aceleración comprobada: PySpark Optimizado logra {bench['speedup_spark_opt_vs_naive']}x menos latencia que PySpark Sin Optimizar (CSV + 200 particiones + SortMergeJoin).",
    ], font_size=15)
    _add_notes(s7, "6:00–6:45 · Mostrar la caída de tiempo paso a paso al introducir Parquet, 2x particiones, BroadcastHashJoin y persist.")

    s8 = prs.slides.add_slide(blank)
    _set_bg(s8)
    _add_header(s8, "Bloque 2 · Benchmark Multi-Motor", "Comparativo Equivalente en 24M (Q1 + Q2 + Q3 · 5 Repeticiones)", "Equivalencia 100%")
    s8.shapes.add_picture(str(FIGURAS_DIR / "fig_benchmark_motores_24m.png"), Inches(0.8), Inches(1.45), width=Inches(11.7))
    _add_bullets(s8, 0.8, 5.75, 11.7, 1.3, [
        "Polars lidera en nodo único por bajo overhead en memoria; PySpark Optimizado reduce drásticamente el costo de JVM y prepara el salto a clúster.",
    ], font_size=15)
    _add_notes(s8, "6:45–7:20 · Comparar los 5 motores y destacar que todos producen conteos idénticos al 100%.")

    s9 = prs.slides.add_slide(blank)
    _set_bg(s9)
    _add_header(s9, "Bloque 2 · Escalabilidad 1x–8x", "Estabilidad sin Errores de Memoria hasta ~192 Meses Equivalentes", "Cero OOM")
    s9.shapes.add_picture(str(FIGURAS_DIR / "fig_escalabilidad_1x_8x.png"), Inches(0.8), Inches(1.45), width=Inches(11.7))
    _add_bullets(s9, 0.8, 5.75, 11.7, 1.3, [
        f"En escala 8x ({bench['scalability_1x_8x'][-1]['registros']:,} registros), PySpark procesa en {bench['scalability_1x_8x'][-1]['spark_opt_s']:.2f} s con RSS controlado y 0 fallos OOM.",
    ], font_size=15)
    _add_notes(s9, "7:20–8:00 · Concluir el Bloque 2 explicando la transición arquitectónica Polars (local) -> PySpark (multi-año / clúster).")

    # --- BLOQUE 3: CONCLUSIONES DE NEGOCIO (Slides 10-13, 4 min) ---
    s10 = prs.slides.add_slide(blank)
    _set_bg(s10)
    _add_header(s10, "Bloque 3 · Conclusiones de Negocio", "Estacionalidad Interanual Verificada: Año 1 vs. Año 2", "8:00 – 12:00 min")
    s10.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_07_yoy.png"), Inches(0.7), Inches(1.45), width=Inches(7.7))
    _add_bullets(s10, 8.6, 1.6, 4.2, 5.2, [
        f"Año 1 (Nov 24–Oct 25): {yoy['registros_anio_1']:,} registros.",
        f"Año 2 (Nov 25–Oct 26): {yoy['registros_anio_2']:,} registros ({yoy['variacion_yoy_pct']:+.2f}%).",
        f"Pico mensual: {yoy['mes_mayor_promedio']['anio_mes']} ({yoy['mes_mayor_promedio']['promedio_diario']:.1f}/día).",
        f"Valle mensual: {yoy['mes_menor_promedio']['anio_mes']} ({yoy['mes_menor_promedio']['promedio_diario']:.1f}/día).",
        "Resuelve la limitación de U4: confirma patrón cíclico y cambio de nivel entre periodos.",
    ], font_size=14)
    _add_notes(s10, "8:00–9:15 · Destacar cómo los 24 meses permiten validar por fin la hipótesis de estacionalidad pendiente desde U4.")

    s11 = prs.slides.add_slide(blank)
    _set_bg(s11)
    _add_header(s11, "Bloque 3 · Conclusiones de Negocio", "Patrones Críticos para la Gestión Operativa del SIES 123", "Hallazgos 24M")
    _add_bullets(s11, 0.7, 1.55, 12.0, 5.4, [
        f"1. Franja horaria crítica distrital: 10:00–10:59 concentra {pico['registros_pico']:,} despachos ({pico['pct_total']}%) frente a {pico['registros_valle']:,} a las 05:00 ({pico['razon_pico_valle']}x).",
        f"2. Concentración territorial: {terr['top3'][0]['localidad']}, {terr['top3'][1]['localidad']} y {terr['top3'][2]['localidad']} suman {terr['top3_share_pct']}% de toda la actividad registrada.",
        f"3. Foco específico por segmento: '{inc['principal']['tipo']}' aporta {inc['principal']['pct']}% del total; en Kennedy su pico se adelanta a 07:00–09:59 ({inc['kennedy_heridos_07_09']:,} casos, {inc['kennedy_heridos_07_09_pct']}% local).",
        "4. Rigor metodológico: Se evita confundir volumen absoluto con riesgo poblacional y se mantienen códigos 1–4 de prioridad sin inferencias.",
    ], font_size=16)
    _add_notes(s11, "9:15–10:30 · Resumir los hallazgos cuantitativos accionables diferenciando promedio agregado vs. segmentos locales.")

    s12 = prs.slides.add_slide(blank)
    _set_bg(s12)
    _add_header(s12, "Bloque 3 · Recomendación Estratégica", "Acciones Priorizadas y Gobierno de Datos para el SIES", "Impacto")
    _add_card(s12, 0.6, 1.55, 3.85, 4.6, "Turnos 09–11 h y 07–10 h", "Auditar disponibilidad de móviles en franja pico distrital (10:00 h) y relevos tempranos (07:00–09:59 h) en Kennedy para heridos accidentales.", C_BURGUNDY)
    _add_card(s12, 4.75, 1.55, 3.85, 4.6, "Cruce con Capacidad", "Integrar tiempos de recepción de llamada, flota activa y población DANE por localidad antes de reasignar ambulancias.", C_TEAL)
    _add_card(s12, 8.9, 1.55, 3.85, 4.6, "Calidad en Origen", "Corregir homologación de catálogos PRIORIDAD_FINAL y validar hashes CKAN en ingesta para evitar recursos duplicados.", C_INK)
    _add_notes(s12, "10:30–11:20 · Presentar las 3 recomendaciones de negocio y gobernanza de datos.")

    s13 = prs.slides.add_slide(blank)
    _set_bg(s13)
    _add_header(s13, "Cierre Ejecutivo", "Sistema Reproducible, Verificado con TDD y Listo en GitHub + Colab", "11:20 – 12:00 min")
    _add_bullets(s13, 0.7, 1.6, 12.0, 4.8, [
        "Cumplimiento integral U1–U5: Pipeline modular Python 3.11 + PySpark 3.5 + Prefect 3 validado mediante suite pytest.",
        "Portabilidad comprobada: Ejecución sin errores de memoria en Google Colab (evidencia documentada en README.md).",
        "Entregables completos en el repositorio GitHub (github.com/apc939/sies-bogota-bigdata-u5): código, notebook Colab, Dashboard HTML, Reporte PDF y presentación.",
    ], font_size=17)
    _add_notes(s13, "11:20–12:00 · Cierre agradeciendo y recordando ubicación del repositorio y entregables.")

    prs.save(target)
    logger.info("Presentación PPTX generada en %s (13 diapositivas)", target)
    return target
