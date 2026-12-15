"""Generador del Guion de Referencia de Video (15 slides autocontenidas, máx. 12 min)."""
from __future__ import annotations

import json
from pathlib import Path

from src.config import AUTHORS, DOCS_DIR, GOLD_DIR
from src.exceptions import get_logger

logger = get_logger(__name__)


def build_video_script(gold_dir: Path | None = None, output_path: Path | None = None) -> Path:
    """Genera docs/Guion_Video_Sustentacion_U5.md alineado a las 15 slides sin cambio de ventana."""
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
**Material único en pantalla:** `presentacion/Sustentacion_Ejecutiva_U5.pptx` (15 diapositivas autocontenidas con capturas reales del Dashboard HTML y Google Colab; **sin cambiar de ventana**).

---

## Checklist Previo a la Grabación
- [ ] Abrir `presentacion/Sustentacion_Ejecutiva_U5.pptx` en modo presentación a pantalla completa.
- [ ] Verificar micrófono limpio, resolución 1080p y cronómetro visible (objetivo: **10:30–11:30 min**, máximo **12:00 min**).

---

## Bloque 1 · Demo del Dashboard con Pantallazos Reales (0:00 – 4:00 min)
**Slides 1–6**

- **0:00 – 1:15 (Slides 1–2):** Saludo e introducción: evolución U4 → U5 pasando a **24 meses reales** (`2024-11` a `2026-10`, **{audit['filas_entrada']:,}** entradas / **{audit['filas_validas']:,}** válidos). Explicar que tanto el navegador como Colab consumen el cubo Gold pre-agregado (`dashboard_cube.json`, 5.45 MiB) y no los CSV crudos.
- **1:15 – 2:10 (Slide 3 — Captura Vista General):** Señalar los **5 KPIs** (`243,132` reg., `333.1`/día, `-11.56%` YoY, `20` localidades, `27` tipos), los 4 filtros sincronizados y los botones Restablecer / Exportar CSV.
- **2:10 – 2:55 (Slide 4 — Captura Filtro Año 2):** Mostrar el recálculo instantáneo al filtrar *Año 2 (Nov 2025–Oct 2026)*: `114,108` registros en `365` días (`312.6`/día).
- **2:55 – 3:35 (Slide 5 — Captura Kennedy + Heridos):** Explicar el cruce `Kennedy + Heridos accidentales` ({inc['kennedy_heridos_total']:,} registros, `16.8`/día, `+54.17%` YoY) y el foco temprano **07:00–09:59** ({inc['kennedy_heridos_07_09']:,} casos).
- **3:35 – 4:00 (Slide 6 — Captura Panel Colab):** Mostrar el panel `ipywidgets` equivalente funcionando dentro de Google Colab mediante `<iframe srcdoc>`.

---

## Bloque 2 · Arquitectura Técnica y Optimizaciones PySpark (4:00 – 8:00 min)
**Slides 7–11**

- **4:00 – 5:15 (Slide 7):** Explicar la arquitectura modular, manejo `try-except`, orquestación **Prefect 3**, resolución real de *schema drift* (CP850/Latin-1, `PRIORIDAD FINAL`, fechas `2025-07`/`2025-08`, exclusión SHA-256 de `9b317edd`) y las **4 optimizaciones Spark**: proyección temprana, `BroadcastHashJoin`, `2–3×` núcleos (`4` Colab / `20` local) + Parquet `anio/mes` (`{audit['particiones_fisicas_anio_mes']}`) y `.persist()`/`.unpersist()`.
- **5:15 – 6:05 (Slide 8 — Captura Colab Flujo Prefect):** Mostrar la ejecución real en Google Colab (`24` particiones, `2.83x` aceleración, `1,945,056` filas 8x sin OOM).
- **6:05 – 6:45 (Slide 9 — Captura Colab Plan Físico):** Señalar en la captura la conservación exacta (`True`) y los 3 operadores `BroadcastHashJoin`.
- **6:45 – 7:25 (Slide 10):** Presentar ablación (`{bench['speedup_spark_opt_vs_naive']}x` local / `2.83x` Colab) y benchmark de 5 motores con **100 % equivalencia numérica** (Polars `0.013 s`, SQLite `0.059 s`, Pandas `0.077 s`, PySpark Opt `0.643 s` vs. Naive `1.332 s`).
- **7:25 – 8:00 (Slide 11):** Mostrar curva de escalabilidad **`1x–8x`** (`{bench['scalability_1x_8x'][-1]['registros']:,}` filas, `0` OOM).

---

## Bloque 3 · Conclusiones de Negocio y Recomendación Final (8:00 – 11:15 min)
**Slides 12–15**

- **8:00 – 9:10 (Slide 12):** Responder la pregunta de estacionalidad: Año 1 (`{yoy['registros_anio_1']:,}`) vs. Año 2 (`{yoy['registros_anio_2']:,}`, **{yoy['variacion_yoy_pct']:+.2f}%**), pico `{yoy['mes_mayor_promedio']['anio_mes']}` y valle `{yoy['mes_menor_promedio']['anio_mes']}`.
- **9:10 – 10:15 (Slide 13):** Resumir pico horario **{pico['hora_pico']:02d}:00 h** (**{pico['razon_pico_valle']}x** vs. 05:00 h), concentración **{terr['top3_share_pct']}%** en **{terr['top3'][0]['localidad']}, {terr['top3'][1]['localidad']} y {terr['top3'][2]['localidad']}** y dominio de *{inc['principal']['tipo']}* ({inc['principal']['pct']}%).
- **10:15 – 11:15 (Slides 14–15):** Recomendaciones accionables (turnos `09:00–10:59` distrital, `07:00–09:59` Kennedy, cruce con flota/tiempos/DANE, códigos 1–4 sin inferir) y cierre con `14/14` pruebas `pytest` y repo GitHub.
"""
    target.write_text(content, encoding="utf-8")
    logger.info("Guion de referencia actualizado en %s", target)
    return target
