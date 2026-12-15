# Guion de Sustentación Ejecutiva — Unidad 5 (Máximo 12 Minutos)

**Proyecto:** SIES 123 Bogotá · Pipeline End-to-End de Producción (24 Meses)  
**Equipo:** Andres Eduardo Parra Charris, Cristian Alonso Cardona Vega, John Harold Diaz Gonzalez, Luis Felipe Mora Lobo, John David Gonzalez Alzate  
**Material único en pantalla:** `presentacion/Sustentacion_Ejecutiva_U5.pptx` (15 diapositivas autocontenidas con capturas reales del Dashboard HTML y Google Colab; **sin cambiar de ventana**).

---

## Checklist Previo a la Grabación
- [ ] Abrir `presentacion/Sustentacion_Ejecutiva_U5.pptx` en modo presentación a pantalla completa.
- [ ] Verificar micrófono limpio, resolución 1080p y cronómetro visible (objetivo: **10:30–11:30 min**, máximo **12:00 min**).

---

## Bloque 1 · Demo del Dashboard con Pantallazos Reales (0:00 – 4:00 min)
**Slides 1–6**

- **0:00 – 1:15 (Slides 1–2):** Saludo e introducción: evolución U4 → U5 pasando a **24 meses reales** (`2024-11` a `2026-10`, **243,924** entradas / **243,132** válidos). Explicar que tanto el navegador como Colab consumen el cubo Gold pre-agregado (`dashboard_cube.json`, 5.45 MiB) y no los CSV crudos.
- **1:15 – 2:10 (Slide 3 — Captura Vista General):** Señalar los **5 KPIs** (`243,132` reg., `333.1`/día, `-11.56%` YoY, `20` localidades, `27` tipos), los 4 filtros sincronizados y los botones Restablecer / Exportar CSV.
- **2:10 – 2:55 (Slide 4 — Captura Filtro Año 2):** Mostrar el recálculo instantáneo al filtrar *Año 2 (Nov 2025–Oct 2026)*: `114,108` registros en `365` días (`312.6`/día).
- **2:55 – 3:35 (Slide 5 — Captura Kennedy + Heridos):** Explicar el cruce `Kennedy + Heridos accidentales` (12,269 registros, `16.8`/día, `+54.17%` YoY) y el foco temprano **07:00–09:59** (2,719 casos).
- **3:35 – 4:00 (Slide 6 — Captura Panel Colab):** Mostrar el panel `ipywidgets` equivalente funcionando dentro de Google Colab mediante `<iframe srcdoc>`.

---

## Bloque 2 · Arquitectura Técnica y Optimizaciones PySpark (4:00 – 8:00 min)
**Slides 7–11**

- **4:00 – 5:15 (Slide 7):** Explicar la arquitectura modular, manejo `try-except`, orquestación **Prefect 3**, resolución real de *schema drift* (CP850/Latin-1, `PRIORIDAD FINAL`, fechas `2025-07`/`2025-08`, exclusión SHA-256 de `9b317edd`) y las **4 optimizaciones Spark**: proyección temprana, `BroadcastHashJoin`, `2–3×` núcleos (`4` Colab / `20` local) + Parquet `anio/mes` (`24`) y `.persist()`/`.unpersist()`.
- **5:15 – 6:05 (Slide 8 — Captura Colab Flujo Prefect):** Mostrar la ejecución real en Google Colab (`24` particiones, `2.83x` aceleración, `1,945,056` filas 8x sin OOM).
- **6:05 – 6:45 (Slide 9 — Captura Colab Plan Físico):** Señalar en la captura la conservación exacta (`True`) y los 3 operadores `BroadcastHashJoin`.
- **6:45 – 7:25 (Slide 10):** Presentar ablación (`2.07x` local / `2.83x` Colab) y benchmark de 5 motores con **100 % equivalencia numérica** (Polars `0.013 s`, SQLite `0.059 s`, Pandas `0.077 s`, PySpark Opt `0.643 s` vs. Naive `1.332 s`).
- **7:25 – 8:00 (Slide 11):** Mostrar curva de escalabilidad **`1x–8x`** (`1,945,056` filas, `0` OOM).

---

## Bloque 3 · Conclusiones de Negocio y Recomendación Final (8:00 – 11:15 min)
**Slides 12–15**

- **8:00 – 9:10 (Slide 12):** Responder la pregunta de estacionalidad: Año 1 (`129,024`) vs. Año 2 (`114,108`, **-11.56%**), pico `2024-12` y valle `2026-07`.
- **9:10 – 10:15 (Slide 13):** Resumir pico horario **10:00 h** (**4.27x** vs. 05:00 h), concentración **34.57%** en **Kennedy, Engativá y Suba** y dominio de *Heridos accidentales* (24.69%).
- **10:15 – 11:15 (Slides 14–15):** Recomendaciones accionables (turnos `09:00–10:59` distrital, `07:00–09:59` Kennedy, cruce con flota/tiempos/DANE, códigos 1–4 sin inferir) y cierre con `14/14` pruebas `pytest` y repo GitHub.
