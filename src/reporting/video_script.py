"""Generador del Guion Cronometrado de Video (máx. 12 min: 4/4/4 min)."""
from __future__ import annotations

import json
from pathlib import Path

from src.config import AUTHORS, DOCS_DIR, GOLD_DIR
from src.exceptions import get_logger

logger = get_logger(__name__)


def build_video_script(gold_dir: Path | None = None, output_path: Path | None = None) -> Path:
    """Genera docs/Guion_Video_Sustentacion_U5.md con métricas reales de la corrida."""
    g_dir = gold_dir or GOLD_DIR
    target = output_path or (DOCS_DIR / "Guion_Video_Sustentacion_U5.md")
    target.parent.mkdir(parents=True, exist_ok=True)

    audit = json.loads((g_dir / "auditoria_calidad_24m.json").read_text(encoding="utf-8"))
    bench = json.loads((g_dir / "benchmark_u5.json").read_text(encoding="utf-8"))
    hallazgos = json.loads((g_dir / "hallazgos_24m.json").read_text(encoding="utf-8"))

    pico = hallazgos["pico_horario"]
    yoy = hallazgos["mensual_yoy"]
    inc = hallazgos["incidentes"]
    terr = hallazgos["territorial"]

    content = f"""# Guion de Sustentación Ejecutiva — Unidad 5 (Máximo 12 Minutos)

**Proyecto:** SIES 123 Bogotá · Pipeline End-to-End de Producción (24 Meses)  
**Equipo:** {", ".join(AUTHORS)}  
**Material de apoyo:** `presentacion/Sustentacion_Ejecutiva_U5.pptx` + `dashboard/Dashboard_Ejecutivo_SIES_U5.html` + Google Colab  

---

## Checklist Previo a la Grabación
- [ ] Abrir `presentacion/Sustentacion_Ejecutiva_U5.pptx` en pantalla completa (o modo presentación).
- [ ] Tener abierto en una pestaña del navegador `dashboard/Dashboard_Ejecutivo_SIES_U5.html`.
- [ ] Tener abierto el cuaderno `notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb` en Google Colab con las salidas ejecutadas.
- [ ] Verificar micrófono limpio, resolución 1080p y cronómetro visible (objetivo: **10:30–11:30 min**, nunca superar **12:00 min**).

---

## Bloque 1 · Demo del Dashboard en Tiempo Real (0:00 – 4:00 min)
**Slides 1–4 + Pestaña `Dashboard_Ejecutivo_SIES_U5.html`**

- **0:00 – 0:40 (Slide 1–2):** Saludo e introducción del caso: consolidamos el proyecto SIES Línea 123 pasando del prototipo de 12 meses de Unidad 4 a **24 meses reales consecutivos** (`2024-11` a `2026-10`, **{audit['filas_entrada']:,}** registros de entrada / **{audit['filas_validas']:,}** válidos).
- **0:40 – 1:45 (Cambiar al Dashboard HTML):** Explicar que el navegador NO procesa archivos CSV crudos; consume un cubo Gold pre-agregado por PySpark (`dashboard_cube.json`). Recorrer los **5 KPIs** superiores y las **7 gráficas**.
- **1:45 – 2:45 (Interacción en vivo — Filtro 1):** Cambiar el filtro **Ciclo / Periodo** entre *Año 1* y *Año 2* para mostrar cómo se actualizan al instante los KPIs, la tabla mensual y el mapa de calor. Restablecer a *24 meses*.
- **2:45 – 3:40 (Interacción en vivo — Filtro 2):** Seleccionar **Localidad = Kennedy** y **Tipo = Heridos accidentales**, señalando cómo el foco horario cambia hacia **07:00–09:59** ({inc['kennedy_heridos_07_09']:,} casos) respecto al pico general de Bogotá (**{pico['hora_pico']:02d}:00 h**).
- **3:40 – 4:00:** Pulsar **Restablecer** y mostrar el botón **Exportar CSV** de la tabla mensual accesible.

---

## Bloque 2 · Arquitectura Técnica y Optimizaciones PySpark (4:00 – 8:00 min)
**Slides 5–9 + Pestaña Google Colab**

- **4:00 – 5:00 (Slide 5):** Explicar el endurecimiento realizado sobre Unidad 4: código modular en GitHub (`src/`), manejo de errores con excepciones de dominio (`try-except`), orquestación con **Prefect 3** (`@flow` y `@task` con reintentos) y resolución real de *schema drift* (`PRIORIDAD FINAL`, encodings CP850/Latin-1/UTF-8, exclusión por SHA-256 del recurso CKAN duplicado `9b317edd`).
- **5:00 – 6:15 (Slide 6 + Colab Celda 3):** Mostrar las **4 optimizaciones clave en PySpark**:
  1. Proyección temprana con `StructType` (solo 4 columnas).
  2. **Broadcast Joins** (`F.broadcast()`) con las 3 tablas dimensionales pequeñas (`< 1 MB`), mostrando la evidencia `BroadcastHashJoin` en `spark_physical_plan.txt`.
  3. Particionamiento óptimo en **`{audit['shuffle_partitions_usado']}` particiones** (`2–3×` núcleos) + Parquet `anio/mes` (`{audit['particiones_fisicas_anio_mes']}` particiones físicas).
  4. Caché selectiva (`.persist(MEMORY_AND_DISK)` + `.unpersist()` en `finally`) sobre `df_silver`.
- **6:15 – 7:20 (Slides 7–8):** Presentar el benchmark sobre 24 meses reales: PySpark Optimizado logra **{bench['speedup_spark_opt_vs_naive']}x** más velocidad frente a PySpark sin optimizar (CSV + 200 particiones + `SortMergeJoin`), con **100 % equivalencia numérica** frente a Polars, Pandas y SQLite.
- **7:20 – 8:00 (Slide 9):** Mostrar la prueba de escalabilidad **`1x–8x`** (hasta **{bench['scalability_1x_8x'][-1]['registros']:,} registros** equivalentes a 192 meses) ejecutada sin errores OOM.

---

## Bloque 3 · Conclusiones de Negocio y Recomendación Final (8:00 – 12:00 min)
**Slides 10–13**

- **8:00 – 9:20 (Slide 10):** Responder la pregunta abierta de Unidad 4 con el comparativo interanual: Año 1 ({yoy['registros_anio_1']:,} reg.) vs. Año 2 ({yoy['registros_anio_2']:,} reg., **{yoy['variacion_yoy_pct']:+.2f}%**). Destacar el mes pico ({yoy['mes_mayor_promedio']['anio_mes']}) y el valle ({yoy['mes_menor_promedio']['anio_mes']}).
- **9:20 – 10:30 (Slide 11):** Resumir los 3 hallazgos operativos de mayor valor:
  - Franja pico distrital a las **{pico['hora_pico']:02d}:00 h** (**{pico['razon_pico_valle']}x** sobre el valle de las {pico['hora_valle']:02d}:00 h).
  - Concentración del **{terr['top3_share_pct']}%** en **{terr['top3'][0]['localidad']}, {terr['top3'][1]['localidad']} y {terr['top3'][2]['localidad']}**.
  - Dominio de *{inc['principal']['tipo']}* ({inc['principal']['pct']}%) con comportamiento horario diferenciado por localidad.
- **10:30 – 11:30 (Slides 12–13):** Recomendación final accionable: auditar relevos y disponibilidad de móviles entre **09:00 y 10:59** a nivel distrital y en **07:00–09:59** en Kennedy, integrando tiempos de recepción, flota activa y población antes de redistribuir recursos. Cierre con el estado listo del repositorio en GitHub y Google Colab.
"""
    target.write_text(content, encoding="utf-8")
    logger.info("Guion de video generado en %s", target)
    return target
