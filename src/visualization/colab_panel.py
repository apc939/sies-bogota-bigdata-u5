"""Panel interactivo ipywidgets para Google Colab alimentado por el cubo Gold de PySpark."""
from __future__ import annotations

from html import escape
from pathlib import Path

from plotly.offline import get_plotlyjs

from src.config import YEAR1_LABEL, YEAR2_LABEL
from src.visualization.charts import aggregate_cube, build_seven_figures, load_dashboard_cube

_PLOTLY_JS_CACHE: str | None = None


def _get_plotly_js() -> str:
    global _PLOTLY_JS_CACHE
    if _PLOTLY_JS_CACHE is None:
        _PLOTLY_JS_CACHE = get_plotlyjs()
    return _PLOTLY_JS_CACHE


def _build_panel_srcdoc(cube: dict, agg: dict, ciclo: str, localidad: str, tipo: str) -> str:
    kpi = agg["indicadores"]
    banner = (
        f"<div style='padding:12px 16px;background:#FAF8F4;border-left:4px solid #0F766E;"
        f"border-radius:6px;color:#182433;font-family:Arial,sans-serif;margin-bottom:14px;'>"
        f"<strong>SIES 123 Bogotá (Cubo Gold PySpark)</strong> · "
        f"Registros: <strong>{kpi['registros']:,}</strong> | "
        f"Días calendario: <strong>{kpi['dias']}</strong> | "
        f"Promedio/día: <strong>{kpi['promedio_diario']:,.1f}</strong> | "
        f"Localidades: <strong>{kpi['localidades']}</strong> | "
        f"Tipos: <strong>{kpi['tipos']}</strong>"
        f"</div>"
    )
    if kpi["registros"] == 0:
        body = (
            banner
            + f"<p style='color:#8C2438;font-weight:bold;font-family:Arial,sans-serif;padding:12px;'>"
            f"Sin registros para la combinación {escape(ciclo)} · {escape(localidad)} · {escape(tipo)}.</p>"
        )
    else:
        charts_html = "".join(
            f"<div style='background:#FFFFFF;border:1px solid #E2DDD5;border-radius:8px;"
            f"padding:8px;margin-bottom:14px;'>"
            f"{fig.to_html(full_html=False, include_plotlyjs=False, config={'responsive': True, 'displaylogo': False})}"
            f"</div>"
            for fig in build_seven_figures(cube, agg).values()
        )
        body = banner + charts_html

    return (
        "<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
        f"<script>{_get_plotly_js()}</script></head>"
        f"<body style='margin:0;padding:8px;background:#FAF8F4;font-family:Arial,sans-serif;'>{body}</body></html>"
    )


def create_colab_dashboard(cube_path: Path | None = None) -> dict:
    """Construye el panel interactivo con 4 filtros sincronizados en Google Colab."""
    import ipywidgets as widgets
    from IPython.display import display

    cube = load_dashboard_cube(cube_path)
    dims = cube["dims"]

    ciclo_dd = widgets.Dropdown(
        options=["Todos (24 meses)", YEAR1_LABEL, YEAR2_LABEL],
        value="Todos (24 meses)",
        description="Ciclo:",
    )
    loc_dd = widgets.Dropdown(
        options=["Todas"] + dims["localidades"],
        value="Todas",
        description="Localidad:",
    )
    tipo_dd = widgets.Dropdown(
        options=["Todos"] + dims["tipos"],
        value="Todos",
        description="Incidente:",
    )
    prio_dd = widgets.Dropdown(
        options=["Todas"] + dims["prioridades"],
        value="Todas",
        description="Prioridad:",
    )
    reset_btn = widgets.Button(description="Restablecer filtros", button_style="info", icon="refresh")
    panel_html = widgets.HTML()

    resetting = False

    def render(_=None):
        if resetting:
            return
        agg = aggregate_cube(
            cube,
            ciclo=ciclo_dd.value,
            localidad=loc_dd.value,
            tipo=tipo_dd.value,
            prioridad=prio_dd.value,
        )
        srcdoc = _build_panel_srcdoc(cube, agg, ciclo_dd.value, loc_dd.value, tipo_dd.value)
        height = 240 if agg["indicadores"]["registros"] == 0 else 2950
        panel_html.value = (
            f'<iframe srcdoc="{escape(srcdoc, quote=True)}" '
            f'style="width:100%;height:{height}px;border:0;background:#FAF8F4;"></iframe>'
        )

    def on_reset(_):
        nonlocal resetting
        resetting = True
        ciclo_dd.value = "Todos (24 meses)"
        loc_dd.value = "Todas"
        tipo_dd.value = "Todos"
        prio_dd.value = "Todas"
        resetting = False
        render()

    for ctrl in (ciclo_dd, loc_dd, tipo_dd, prio_dd):
        ctrl.observe(render, names="value")
    reset_btn.on_click(on_reset)

    ui = widgets.VBox(
        [
            widgets.HBox([ciclo_dd, loc_dd]),
            widgets.HBox([tipo_dd, prio_dd, reset_btn]),
            panel_html,
        ]
    )
    render()
    display(ui)
    return {
        "ciclo": ciclo_dd,
        "localidad": loc_dd,
        "tipo": tipo_dd,
        "prioridad": prio_dd,
        "reset": reset_btn,
        "panel_html": panel_html,
        "render": render,
    }
