"""Construcción de las 7 figuras Plotly ejecutivas desde el cubo Gold pre-agregado."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from src.catalogs import TIPO_ALIASES
from src.config import FIGURAS_DIR, GOLD_DIR, YEAR1_END_EXCLUSIVE, YEAR1_LABEL, YEAR2_LABEL
from src.exceptions import DashboardExportError, get_logger

logger = get_logger(__name__)

COLORES = {
    "tinta": "#233B55",
    "principal": "#8C2438",
    "turquesa": "#0F766E",
    "secundario": "#526F8D",
    "fondo": "#FAF8F4",
    "gris": "#737D88",
}

PALETA = ["#8C2438", "#233B55", "#0F766E", "#667D94", "#AF925B", "#B47481", "#8A8178", "#887C90"]
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
PRIORIDADES_ORDEN = [
    "Crítica",
    "Alta",
    "Media",
    "Baja",
    "Código 1 (sin equivalencia)",
    "Código 2 (sin equivalencia)",
    "Código 3 (sin equivalencia)",
    "Código 4 (sin equivalencia)",
    "Sin dato",
]
PRIORIDAD_COLORES = {
    "Crítica": "#8C2438",
    "Alta": "#B65D69",
    "Media": "#526F8D",
    "Baja": "#0F766E",
    "Código 1 (sin equivalencia)": "#64748B",
    "Código 2 (sin equivalencia)": "#94A3B8",
    "Código 3 (sin equivalencia)": "#CBD5E1",
    "Código 4 (sin equivalencia)": "#CBD5E1",
    "Sin dato": "#B5B8BC",
}


def load_dashboard_cube(cube_path: Path | None = None) -> dict:
    """Carga el cubo Gold pre-agregado generado por PySpark."""
    target = cube_path or (GOLD_DIR / "dashboard_cube.json")
    if not target.exists():
        raise DashboardExportError(f"No existe el cubo Gold en {target}")
    return json.loads(target.read_text(encoding="utf-8"))


def colores_tipos(tipos: list[str]) -> dict[str, str]:
    """Asigna colores determinísticos por tipo de incidente (estables ante filtros)."""
    canon = sorted(set(TIPO_ALIASES.values()))
    mapa = {t: PALETA[i % len(PALETA)] for i, t in enumerate(canon)}
    for t in sorted(set(tipos) - set(mapa)):
        idx = int(hashlib.sha256(t.encode("utf-8")).hexdigest()[:8], 16)
        mapa[t] = PALETA[idx % len(PALETA)]
    mapa["Otros tipos"] = "#A1A9B2"
    return mapa


def aggregate_cube(
    cube: dict,
    ciclo: str = "Todos (24 meses)",
    localidad: str = "Todas",
    tipo: str = "Todos",
    prioridad: str = "Todas",
) -> dict:
    """Agrega el cubo Gold aplicando los 4 filtros sincronizados sin leer datos crudos."""
    dims = cube["dims"]
    fechas = dims["fechas"]
    meses = dims["meses"]
    locs = dims["localidades"]
    tipos = dims["tipos"]
    prios = dims["prioridades"]

    loc_filter = locs.index(localidad) if localidad != "Todas" and localidad in locs else None
    tipo_filter = tipos.index(tipo) if tipo != "Todos" and tipo in tipos else None
    prio_filter = prios.index(prioridad) if prioridad != "Todas" and prioridad in prios else None

    # Determinar índices de fechas y meses válidos según ciclo
    if ciclo == YEAR1_LABEL:
        valid_day_idxs = {i for i, d in enumerate(fechas) if d < YEAR1_END_EXCLUSIVE}
        valid_mes_idxs = {i for i, m in enumerate(meses) if m < YEAR1_END_EXCLUSIVE[:7]}
    elif ciclo == YEAR2_LABEL:
        valid_day_idxs = {i for i, d in enumerate(fechas) if d >= YEAR1_END_EXCLUSIVE}
        valid_mes_idxs = {i for i, m in enumerate(meses) if m >= YEAR1_END_EXCLUSIVE[:7]}
    else:
        valid_day_idxs = set(range(len(fechas)))
        valid_mes_idxs = set(range(len(meses)))

    sorted_days = sorted(valid_day_idxs)
    daily_counts = {fechas[i]: 0 for i in sorted_days}
    loc_counts: dict[str, int] = {}
    tipo_counts: dict[str, int] = {}
    prio_month_counts: dict[tuple[str, str], int] = {}

    for d_i, l_i, t_i, p_i, cnt in cube["daily_cube"]:
        if d_i not in valid_day_idxs:
            continue
        if loc_filter is not None and l_i != loc_filter:
            continue
        if tipo_filter is not None and t_i != tipo_filter:
            continue
        if prio_filter is not None and p_i != prio_filter:
            continue

        d_str = fechas[d_i]
        m_str = d_str[:7]
        l_name = locs[l_i]
        t_name = tipos[t_i]
        p_name = prios[p_i]

        daily_counts[d_str] += cnt
        loc_counts[l_name] = loc_counts.get(l_name, 0) + cnt
        tipo_counts[t_name] = tipo_counts.get(t_name, 0) + cnt
        prio_month_counts[(m_str, p_name)] = prio_month_counts.get((m_str, p_name), 0) + cnt

    heatmap = [[0] * 24 for _ in range(7)]
    for m_i, wd, hr, l_i, t_i, p_i, cnt in cube["hourly_cube"]:
        if m_i not in valid_mes_idxs:
            continue
        if loc_filter is not None and l_i != loc_filter:
            continue
        if tipo_filter is not None and t_i != tipo_filter:
            continue
        if prio_filter is not None and p_i != prio_filter:
            continue
        heatmap[wd][hr] += cnt

    # Construir series Pandas compactas para las 7 gráficas
    s_diario = pd.Series(daily_counts).sort_index()
    s_diario.index = pd.to_datetime(s_diario.index)
    s_mensual = s_diario.groupby(s_diario.index.to_period("M")).agg(["sum", "count", "mean"])
    s_mensual.columns = ["registros", "dias", "promedio"]

    total_regs = int(s_diario.sum())
    n_days = len(s_diario)
    return {
        "diario": s_diario,
        "mensual": s_mensual,
        "heatmap": heatmap,
        "localidades": pd.Series(loc_counts).sort_values(ascending=False) if loc_counts else pd.Series(dtype=int),
        "tipos": pd.Series(tipo_counts).sort_values(ascending=False) if tipo_counts else pd.Series(dtype=int),
        "prio_month": prio_month_counts,
        "meses_activos": sorted({fechas[i][:7] for i in sorted_days}),
        "indicadores": {
            "registros": total_regs,
            "dias": n_days,
            "promedio_diario": round(total_regs / max(1, n_days), 2),
            "localidades": len(loc_counts),
            "tipos": len(tipo_counts),
        },
    }


def _apply_style(fig: go.Figure, title: str, subtitle: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title={"text": f"{title}<br><sup>{subtitle}</sup>", "font": {"size": 17, "color": COLORES["tinta"]}, "x": 0.02},
        template="plotly_white",
        height=height,
        margin={"l": 58, "r": 26, "t": 84, "b": 54},
        font={"family": "Inter, Arial, sans-serif", "size": 12, "color": COLORES["tinta"]},
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        hoverlabel={"bgcolor": "#FFFFFF", "font_size": 12},
        legend={"orientation": "h", "y": -0.22, "x": 0},
    )
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor="#EDF0F2", zeroline=False, automargin=True)
    return fig


def build_seven_figures(cube: dict, agg: dict) -> dict[str, go.Figure]:
    """Construye las 7 figuras Plotly interactivas a partir de los cubos agregados."""
    diario = agg["diario"]
    mensual = agg["mensual"]

    # 1. Pulso diario + promedio mensual
    fig_diario = go.Figure()
    if len(diario):
        mensual_aligned = mensual.reindex(diario.index.to_period("M"))
        fig_diario.add_trace(
            go.Scatter(
                x=diario.index,
                y=diario.values,
                mode="lines",
                name="Volumen diario",
                line={"color": COLORES["principal"], "width": 1.4},
            )
        )
        fig_diario.add_trace(
            go.Scatter(
                x=diario.index,
                y=mensual_aligned["promedio"].values,
                mode="lines",
                name="Promedio mensual / día",
                line={"color": COLORES["turquesa"], "width": 2.3, "dash": "dash"},
            )
        )
    _apply_style(fig_diario, "01 · Pulso diario (24 meses)", "Registros diarios y promedio por día calendario del mes")

    # 2. Mapa de calor semanal-horario
    fig_calor = go.Figure(
        go.Heatmap(
            z=agg["heatmap"],
            x=list(range(24)),
            y=DIAS,
            colorscale=[[0, "#FAF8F4"], [0.45, "#C7828C"], [1, "#8C2438"]],
            colorbar={"title": "Registros"},
        )
    )
    fig_calor.update_yaxes(autorange="reversed")
    fig_calor.update_xaxes(dtick=3, title="Hora del día")
    _apply_style(fig_calor, "02 · Ritmo semanal y horario", "Concentración por día de semana (Lun–Dom) y hora (0–23)")

    # 3. Ranking Top 10 localidades
    s_loc = agg["localidades"].head(10)
    fig_loc = go.Figure(
        go.Bar(
            x=s_loc.values[::-1] if len(s_loc) else [],
            y=s_loc.index[::-1] if len(s_loc) else [],
            orientation="h",
            marker_color=COLORES["principal"],
            text=[f"{int(v):,}" for v in s_loc.values[::-1]] if len(s_loc) else [],
            textposition="outside",
        )
    )
    _apply_style(fig_loc, "03 · Concentración territorial", "Diez localidades con mayor volumen registrado")

    # 4. Treemap tipos de incidente
    s_tipo = agg["tipos"]
    cmap = colores_tipos(list(s_tipo.index))
    if len(s_tipo) > 12:
        top12 = s_tipo.iloc[:12].copy()
        otros = int(s_tipo.iloc[12:].sum())
        top12["Otros tipos"] = otros
        s_plot = top12
    else:
        s_plot = s_tipo
    fig_tipos = go.Figure(
        go.Treemap(
            labels=list(s_plot.index),
            parents=[""] * len(s_plot),
            values=[int(v) for v in s_plot.values],
            marker={"colors": [cmap.get(k, "#667D94") for k in s_plot.index]},
            textinfo="label+percent entry",
        )
    )
    _apply_style(fig_tipos, "04 · Composición por tipo de incidente", "Doce categorías principales y resto agrupado")

    # 5. Área apilada mensual por prioridad
    meses_activos = agg["meses_activos"]
    prios_presentes = [p for p in PRIORIDADES_ORDEN if any((m, p) in agg["prio_month"] for m in meses_activos)]
    fig_prio = go.Figure()
    for p in prios_presentes:
        vals = [agg["prio_month"].get((m, p), 0) for m in meses_activos]
        fig_prio.add_trace(
            go.Scatter(
                x=meses_activos,
                y=vals,
                mode="lines",
                stackgroup="one",
                name=p,
                line={"width": 0.6, "color": PRIORIDAD_COLORES.get(p, "#64748B")},
                fillcolor=PRIORIDAD_COLORES.get(p, "#64748B"),
            )
        )
    _apply_style(fig_prio, "05 · Mezcla mensual por prioridad", "Evolución mensual conservando códigos 1–4 sin inferencia")

    # 6. Variabilidad por día de semana (boxplots)
    fig_sem = go.Figure()
    if len(diario):
        for wd_idx, wd_name in enumerate(DIAS):
            vals = diario[diario.index.day_of_week == wd_idx].values
            color = COLORES["principal"] if wd_idx < 5 else COLORES["turquesa"]
            fig_sem.add_trace(
                go.Box(
                    y=vals,
                    name=wd_name,
                    marker_color=color,
                    boxmean=True,
                )
            )
    _apply_style(fig_sem, "06 · Variabilidad por día de la semana", "Distribución diaria (incluye mediana, IQR y media)")

    # 7. Comparativo Interanual Año 1 vs Año 2 (Estacionalidad)
    rel_labels = ["Nov", "Dic", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct"]
    y1_vals, y2_vals = [], []
    for idx, _ in enumerate(rel_labels, start=1):
        m_num = ((10 + idx - 1) % 12) + 1
        ym1 = f"{2024 if m_num >= 11 else 2025}-{m_num:02d}"
        ym2 = f"{2025 if m_num >= 11 else 2026}-{m_num:02d}"
        y1_vals.append(
            float(mensual.loc[pd.Period(ym1, freq="M"), "promedio"])
            if pd.Period(ym1, freq="M") in mensual.index
            else None
        )
        y2_vals.append(
            float(mensual.loc[pd.Period(ym2, freq="M"), "promedio"])
            if pd.Period(ym2, freq="M") in mensual.index
            else None
        )

    fig_yoy = go.Figure()
    fig_yoy.add_trace(
        go.Scatter(
            x=rel_labels,
            y=y1_vals,
            mode="lines+markers",
            name=YEAR1_LABEL,
            line={"color": COLORES["tinta"], "width": 2.5},
        )
    )
    fig_yoy.add_trace(
        go.Scatter(
            x=rel_labels,
            y=y2_vals,
            mode="lines+markers",
            name=YEAR2_LABEL,
            line={"color": COLORES["turquesa"], "width": 2.8},
        )
    )
    _apply_style(
        fig_yoy,
        "07 · Estacionalidad Interanual (Año 1 vs. Año 2)",
        "Promedio diario por mes calendario alineado (Noviembre a Octubre)",
    )

    return {
        "diario": fig_diario,
        "calor": fig_calor,
        "localidades": fig_loc,
        "tipos": fig_tipos,
        "prioridades": fig_prio,
        "semana": fig_sem,
        "yoy": fig_yoy,
    }


def export_gold_figures(
    cube_path: Path | None = None,
    figuras_dir: Path | None = None,
) -> list[Path]:
    """Renderiza las 7 figuras del cubo Gold completo en PNG de alta resolución."""
    cube = load_dashboard_cube(cube_path)
    agg = aggregate_cube(cube)
    figs = build_seven_figures(cube, agg)
    out_dir = figuras_dir or FIGURAS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    exported: list[Path] = []
    for idx, (key, fig) in enumerate(figs.items(), start=1):
        out_path = out_dir / f"fig_u5_{idx:02d}_{key}.png"
        try:
            fig.write_image(out_path, width=1120, height=560, scale=2)
            exported.append(out_path)
        except Exception as exc:
            logger.warning("Exportación PNG omitida para %s (entorno sin Chromium/Kaleido): %s", out_path.name, exc)
            break
    return exported
