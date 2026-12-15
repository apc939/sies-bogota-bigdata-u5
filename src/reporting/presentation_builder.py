"""Generador de la Presentación Ejecutiva editable (.pptx) autocontenida (15 slides, 4/4/4 min)."""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from src.config import (
    AUTHORS,
    COURSE_NAME,
    EVIDENCIAS_DIR,
    FIGURAS_DIR,
    GOLD_DIR,
    INSTITUTION,
    PRESENTACION_DIR,
    PROFESSOR_NAME,
)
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
    p_t.font.size = Pt(23)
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
        p.space_after = Pt(8)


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
    p1.font.size = Pt(24)
    p1.font.bold = True
    p1.font.color.rgb = C_INK
    p2 = tf.add_paragraph()
    p2.text = label
    p2.font.size = Pt(12)
    p2.font.color.rgb = C_MUTED


def _add_caption_bar(slide, text: str, top: float = 6.55):
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(top), Inches(12.1), Inches(0.75))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(13.5)
    p.font.color.rgb = C_INK


def _add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def build_executive_presentation(
    gold_dir: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Genera presentación 16:9 autocontenida de 15 diapositivas con capturas reales."""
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
    p4.text = "\n\nEquipo: " + " · ".join(AUTHORS) + f"\nDocente: {PROFESSOR_NAME} | Sustentación Autocontenida (Máx. 12 min)"
    p4.font.size = Pt(13)
    p4.font.color.rgb = C_INK
    _add_notes(s1, "Slide 1 · Portada y presentación del alcance 24 meses reales (2024-11 a 2026-10).")

    # --- BLOQUE 1: DEMO DEL DASHBOARD CON PANTALLAZOS REALES (Slides 2-6, 4 min) ---
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2)
    _add_header(s2, "Bloque 1 · Demo del Dashboard", "De prototipo Pandas (12M) a Sistema Dual sobre Cubos Gold (24M)", "0:00 – 4:00 min")
    _add_card(s2, 0.6, 1.5, 2.85, 1.45, f"{audit['filas_entrada']:,}", "Registros reales (24 meses)", C_BURGUNDY)
    _add_card(s2, 3.65, 1.5, 2.85, 1.45, f"{audit['filas_validas']:,}", "Válidos en Silver Parquet", C_TEAL)
    _add_card(s2, 6.7, 1.5, 2.85, 1.45, f"{hallazgos['promedio_diario_global']:.1f}", "Promedio diario (730 días)", C_INK)
    _add_card(s2, 9.75, 1.5, 2.95, 1.45, f"{yoy['variacion_yoy_pct']:+.2f}%", "Variación YoY (Año 2 vs 1)", C_TEAL)
    _add_bullets(s2, 0.6, 3.3, 12.0, 3.6, [
        "El navegador y Google Colab NO cargan CSV crudos: consumen exclusivamente data/gold/dashboard_cube.json (5.45 MiB) pre-agregado por PySpark.",
        "4 filtros sincronizados: Ciclo/Periodo, Localidad (20 oficiales), Tipo de incidente (27 categorías) y Prioridad Final.",
        "7 visualizaciones Plotly reactivas + tabla mensual accesible con descarga CSV y manejo explícito de selecciones vacías.",
        "Preservación rigurosa del dominio: códigos numéricos 1–4 conservados sin inferencia arbitraria.",
    ])
    _add_notes(s2, "Slide 2 · Explicar arquitectura desacoplada del Dashboard alimentado por cubos Gold.")

    s3 = prs.slides.add_slide(blank)
    _set_bg(s3)
    _add_header(s3, "Bloque 1 · Demo del Dashboard", "Evidencia 1: Vista General Completa (24 Meses · 243,132 Registros)", "Captura real")
    s3.shapes.add_picture(str(EVIDENCIAS_DIR / "dash_vista_general_24m.png"), Inches(1.45), Inches(1.38), height=Inches(5.05))
    _add_caption_bar(
        s3,
        "Estado inicial del Dashboard HTML autónomo: 243,132 registros válidos en 730 días calendario (333.1 prom./día), variación interanual -11.56%, 20 localidades activas y 27 categorías.",
    )
    _add_notes(s3, "Slide 3 · Mostrar la vista general real del Dashboard HTML sin cambiar de ventana.")

    s4 = prs.slides.add_slide(blank)
    _set_bg(s4)
    _add_header(s4, "Bloque 1 · Demo del Dashboard", "Evidencia 2: Filtro Ciclo Año 2 (Nov 2025 – Oct 2026)", "Captura real")
    s4.shapes.add_picture(str(EVIDENCIAS_DIR / "dash_filtro_anio2.png"), Inches(1.45), Inches(1.38), height=Inches(5.05))
    _add_caption_bar(
        s4,
        "Al filtrar Ciclo = Año 2, los KPIs y las 7 gráficas se recalculan al instante: 114,108 registros en 365 días (312.6 prom./día), preservando la franja pico a las 10:00 h.",
    )
    _add_notes(s4, "Slide 4 · Mostrar recálculo instantáneo del Dashboard al filtrar el Año 2.")

    s5 = prs.slides.add_slide(blank)
    _set_bg(s5)
    _add_header(s5, "Bloque 1 · Demo del Dashboard", "Evidencia 3: Filtro Cruzado Kennedy + Heridos Accidentales", "Captura real")
    s5.shapes.add_picture(str(EVIDENCIAS_DIR / "dash_filtro_kennedy_heridos.png"), Inches(1.45), Inches(1.38), height=Inches(5.05))
    _add_caption_bar(
        s5,
        f"Filtro cruzado Kennedy + Heridos accidentales: {inc['kennedy_heridos_total']:,} registros (16.8/día, +54.17% YoY); el foco horario se adelanta a 07:00–09:59 ({inc['kennedy_heridos_07_09']:,} casos, {inc['kennedy_heridos_07_09_pct']}% local).",
    )
    _add_notes(s5, "Slide 5 · Mostrar el filtro cruzado Kennedy + Heridos accidentales y su contraste frente al promedio distrital.")

    s6 = prs.slides.add_slide(blank)
    _set_bg(s6)
    _add_header(s6, "Bloque 1 · Demo del Dashboard", "Evidencia 4: Panel Interactivo Equivalente en Google Colab", "Captura Colab")
    s6.shapes.add_picture(str(EVIDENCIAS_DIR / "colab_ejecucion_exitosa3.png"), Inches(0.65), Inches(1.42), width=Inches(12.0))
    _add_caption_bar(
        s6,
        "Panel ipywidgets en Google Colab (Celda 5) renderizado vía <iframe srcdoc> offline sobre el mismo cubo Gold de PySpark, con filtros sincronizados y botón Restablecer.",
        top=6.62,
    )
    _add_notes(s6, "Slide 6 · Evidencia real de que el mismo dashboard funciona interactivamente dentro de Google Colab.")

    # --- BLOQUE 2: ARQUITECTURA TÉCNICA Y OPTIMIZACIONES PYSPARK (Slides 7-11, 4 min) ---
    s7 = prs.slides.add_slide(blank)
    _set_bg(s7)
    _add_header(s7, "Bloque 2 · Arquitectura Técnica", "Refactorización Modular, Prefect 3, Schema Drift y 4 Optimizaciones Spark", "4:00 – 8:00 min")
    _add_bullets(s7, 0.6, 1.4, 12.0, 2.5, [
        "Orquestación Prefect 3 (@flow / @task con retries y try-except) sobre repositorio modular GitHub (apc939/sies-bogota-bigdata-u5).",
        "Resolución real de Schema Drift 24M: CP850/Latin-1/UTF-8, CR aislado, PRIORIDAD FINAL, fechas 2025-07/2025-08 y exclusión SHA-256 del duplicado CKAN 9b317edd.",
    ], font_size=14)
    _add_card(s7, 0.6, 3.35, 2.9, 3.2, "Proyección", "StructType explícito leyendo solo 4 columnas; elimina doble escaneo de inferSchema.", C_INK)
    _add_card(s7, 3.68, 3.35, 2.9, 3.2, "BroadcastHashJoin", "F.broadcast() sobre 3 dimensiones (<1 MB); evita shuffles sobre la tabla de hechos.", C_TEAL)
    _add_card(s7, 6.76, 3.35, 2.9, 3.2, "2–3x Particiones", "4 particiones en Colab (2 cores) y 20 en local (10 cores) + Parquet anio/mes (24).", C_BURGUNDY)
    _add_card(s7, 9.84, 3.35, 2.9, 3.2, ".persist() Selectivo", "MEMORY_AND_DISK únicamente en df_silver con .unpersist() garantizado en finally.", C_TEAL)
    _add_notes(s7, "Slide 7 · Explicar la arquitectura Prefect 3, el schema drift real y las 4 optimizaciones PySpark.")

    s8 = prs.slides.add_slide(blank)
    _set_bg(s8)
    _add_header(s8, "Bloque 2 · Evidencia en Google Colab", "Ejecución End-to-End en Colab: 24 Meses, Escalabilidad 8x y 2.83x Speedup", "Captura Colab")
    s8.shapes.add_picture(str(EVIDENCIAS_DIR / "colab_ejecucion_exitosa1.png"), Inches(0.85), Inches(1.38), height=Inches(5.15))
    _add_caption_bar(
        s8,
        "Ejecución real en Google Colab (Celda 2): 243,924 entradas -> 243,132 válidas + 792 cuarentena, 24 particiones anio/mes, 2.83x aceleración en Spark y 1,945,056 filas (8x) sin errores OOM.",
        top=6.62,
    )
    _add_notes(s8, "Slide 8 · Mostrar la ejecución completa real de Prefect 3 + PySpark en Google Colab.")

    s9 = prs.slides.add_slide(blank)
    _set_bg(s9)
    _add_header(s9, "Bloque 2 · Optimizaciones PySpark", "Auditoría de Conservación y Plan Físico Real (BroadcastHashJoin)", "Captura Colab")
    s9.shapes.add_picture(str(EVIDENCIAS_DIR / "colab_ejecucion_exitosa2.png"), Inches(0.55), Inches(1.48), width=Inches(12.2))
    _add_caption_bar(
        s9,
        "Salida de auditoría en Google Colab (Celda 3): conservación exacta verificada (True), shuffle_partitions = 4 (2x núcleos), 24 particiones físicas y 3 operadores BroadcastHashJoin.",
        top=6.42,
    )
    _add_notes(s9, "Slide 9 · Evidencia verificable del plan físico con BroadcastExchange y BroadcastHashJoin en Colab.")

    s10 = prs.slides.add_slide(blank)
    _set_bg(s10)
    _add_header(s10, "Bloque 2 · Evaluación Cuantitativa", "Ablación de Optimizaciones y Benchmark Multi-Motor (24M · Equivalencia 100%)", "Local & Colab")
    s10.shapes.add_picture(str(FIGURAS_DIR / "fig_optimizaciones_spark.png"), Inches(0.55), Inches(1.5), width=Inches(6.05))
    s10.shapes.add_picture(str(FIGURAS_DIR / "fig_benchmark_motores_24m.png"), Inches(6.75), Inches(1.5), width=Inches(6.05))
    _add_bullets(s10, 0.6, 5.15, 12.1, 1.9, [
        f"PySpark Optimizado logra {bench['speedup_spark_opt_vs_naive']}x menor latencia en local (0.643 s vs 1.332 s) y 2.83x en Colab (1.416 s vs 4.006 s).",
        "En nodo único, Polars lidera (0.013 s), seguido de SQLite (0.059 s) y Pandas (0.077 s), confirmando cuándo usar procesamiento local vs. distribuido.",
    ], font_size=14)
    _add_notes(s10, "Slide 10 · Comparar la ablación de Spark y el benchmark de los 5 motores.")

    s11 = prs.slides.add_slide(blank)
    _set_bg(s11)
    _add_header(s11, "Bloque 2 · Escalabilidad 1x–8x", "Estabilidad sin Errores de Memoria hasta ~192 Meses Equivalentes", "Cero OOM")
    s11.shapes.add_picture(str(FIGURAS_DIR / "fig_escalabilidad_1x_8x.png"), Inches(0.8), Inches(1.45), width=Inches(11.7))
    _add_bullets(s11, 0.8, 5.8, 11.7, 1.2, [
        f"En escala 8x ({bench['scalability_1x_8x'][-1]['registros']:,} registros), PySpark procesa en {bench['scalability_1x_8x'][-1]['spark_opt_s']:.3f} s ({bench['scalability_1x_8x'][-1]['spark_throughput_rps']:,.0f} filas/s) con RSS estable y 0 fallos OOM.",
    ], font_size=15)
    _add_notes(s11, "Slide 11 · Concluir el Bloque 2 con la curva de escalabilidad 1x–8x sin OOM.")

    # --- BLOQUE 3: CONCLUSIONES DE NEGOCIO (Slides 12-15, 4 min) ---
    s12 = prs.slides.add_slide(blank)
    _set_bg(s12)
    _add_header(s12, "Bloque 3 · Conclusiones de Negocio", "Estacionalidad Interanual Verificada: Año 1 vs. Año 2", "8:00 – 12:00 min")
    s12.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_07_yoy.png"), Inches(0.7), Inches(1.45), width=Inches(7.7))
    _add_bullets(s12, 8.6, 1.6, 4.2, 5.2, [
        f"Año 1 (Nov 24–Oct 25): {yoy['registros_anio_1']:,} registros.",
        f"Año 2 (Nov 25–Oct 26): {yoy['registros_anio_2']:,} registros ({yoy['variacion_yoy_pct']:+.2f}%).",
        f"Pico mensual: {yoy['mes_mayor_promedio']['anio_mes']} ({yoy['mes_mayor_promedio']['promedio_diario']:.1f}/día).",
        f"Valle mensual: {yoy['mes_menor_promedio']['anio_mes']} ({yoy['mes_menor_promedio']['promedio_diario']:.1f}/día).",
        "Resuelve la limitación de U4: confirma patrón cíclico (caídas en enero y junio–julio) con cambio de nivel.",
    ], font_size=14)
    _add_notes(s12, "Slide 12 · Explicar la estacionalidad interanual de 24 meses.")

    s13 = prs.slides.add_slide(blank)
    _set_bg(s13)
    _add_header(s13, "Bloque 3 · Conclusiones de Negocio", "Concentración Territorial, Horaria y Tipología (24 Meses)", "Hallazgos 24M")
    s13.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_03_localidades.png"), Inches(0.55), Inches(1.48), width=Inches(6.05))
    s13.shapes.add_picture(str(FIGURAS_DIR / "fig_u5_04_tipos.png"), Inches(6.75), Inches(1.48), width=Inches(6.05))
    _add_bullets(s13, 0.6, 5.08, 12.1, 2.0, [
        f"Franja pico distrital 10:00–10:59 ({pico['registros_pico']:,} registros, {pico['pct_total']}%; {pico['razon_pico_valle']}x vs. 05:00 h). Viernes lidera con 339.7/día.",
        f"{terr['top3'][0]['localidad']}, {terr['top3'][1]['localidad']} y {terr['top3'][2]['localidad']} reúnen {terr['top3_share_pct']}% del volumen; '{inc['principal']['tipo']}' aporta {inc['principal']['pct']}%.",
    ], font_size=14)
    _add_notes(s13, "Slide 13 · Resumir los hallazgos horarios, territoriales y de incidentes sobre 24 meses.")

    s14 = prs.slides.add_slide(blank)
    _set_bg(s14)
    _add_header(s14, "Bloque 3 · Recomendación Estratégica", "Acciones Priorizadas y Gobierno de Datos para el SIES 123", "Impacto")
    _add_card(s14, 0.6, 1.55, 3.85, 4.6, "Turnos 09–11 h y 07–10 h", "Auditar disponibilidad de móviles en franja pico distrital (10:00 h) y relevos tempranos (07:00–09:59 h) en Kennedy para heridos accidentales.", C_BURGUNDY)
    _add_card(s14, 4.75, 1.55, 3.85, 4.6, "Cruce con Capacidad", "Integrar tiempos de recepción de llamada, flota activa y población DANE antes de reasignar ambulancias; conservar códigos 1–4 sin inferir.", C_TEAL)
    _add_card(s14, 8.9, 1.55, 3.85, 4.6, "Calidad en Origen", "Institucionalizar homologación de PRIORIDAD_FINAL y validación SHA-256 en Datos Abiertos para evitar archivos duplicados.", C_INK)
    _add_notes(s14, "Slide 14 · Presentar las 3 recomendaciones operativas y metodológicas.")

    s15 = prs.slides.add_slide(blank)
    _set_bg(s15)
    _add_header(s15, "Cierre Ejecutivo", "Sistema Reproducible, Verificado con TDD y Publicado en GitHub", "Fin · <12 min")
    _add_bullets(s15, 0.7, 1.65, 12.0, 4.8, [
        "Consolidación U1–U5: Pipeline modular Python 3.11 + PySpark 3.5 + Prefect 3 validado con 14/14 pruebas pytest en verde.",
        "Portabilidad comprobada: Ejecución íntegra sin errores de memoria tanto en entorno local como en Google Colab (evidencias integradas).",
        "Entregables completos en GitHub (github.com/apc939/sies-bogota-bigdata-u5): código, notebook Colab, Dashboard HTML, Reporte APA 7 PDF y presentación.",
    ], font_size=17)
    _add_notes(s15, "Slide 15 · Cierre agradeciendo la atención.")

    prs.save(target)
    logger.info("Presentación PPTX autocontenida generada en %s (15 diapositivas)", target)
    return target
