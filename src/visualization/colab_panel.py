"""Panel interactivo ipywidgets para Google Colab alimentado por el cubo Gold de PySpark."""
from __future__ import annotations

from html import escape
from pathlib import Path

from src.config import YEAR1_LABEL, YEAR2_LABEL
from src.visualization.charts import aggregate_cube, build_seven_figures, load_dashboard_cube


def create_colab_dashboard(cube_path: Path | None = None) -> dict:
    """Construye el panel interactivo con 4 filtros sincronizados en Google Colab."""
    import ipywidgets as widgets
    from IPython.display import HTML, clear_output, display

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
    output = widgets.Output()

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
        kpi = agg["indicadores"]
        with output:
            clear_output(wait=True)
            banner = (
                f"<div style='padding:12px 16px;background:#FAF8F4;border-left:4px solid #0F766E;"
                f"color:#182433;font-family:Arial,sans-serif;margin-bottom:10px;'>"
                f"<strong>SIES 123 Bogotá (Cubo Gold PySpark)</strong> · "
                f"Registros: <strong>{kpi['registros']:,}</strong> | "
                f"Días calendario: <strong>{kpi['dias']}</strong> | "
                f"Promedio/día: <strong>{kpi['promedio_diario']:,.1f}</strong> | "
                f"Localidades: <strong>{kpi['localidades']}</strong> | "
                f"Tipos: <strong>{kpi['tipos']}</strong>"
                f"</div>"
            )
            display(HTML(banner))
            if kpi["registros"] == 0:
                display(
                    HTML(
                        f"<p style='color:#8C2438;font-weight:bold;'>Sin registros para la combinación "
                        f"{escape(ciclo_dd.value)} · {escape(loc_dd.value)} · {escape(tipo_dd.value)}.</p>"
                    )
                )
                return
            for fig in build_seven_figures(cube, agg).values():
                fig.show()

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
            output,
        ]
    )
    display(ui)
    render()
    return {
        "ciclo": ciclo_dd,
        "localidad": loc_dd,
        "tipo": tipo_dd,
        "prioridad": prio_dd,
        "reset": reset_btn,
        "output": output,
        "render": render,
    }
