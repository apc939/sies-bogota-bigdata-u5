# Evidencia Visual de Ejecución en Google Colab

De acuerdo con los lineamientos finales del curso (`repo_final_big_data.png`), la validación en la nube se realiza en **Google Colab** (no Databricks).

## Pasos para adjuntar la captura real tras subir el repositorio a GitHub

1. Sube esta carpeta `sies-bogota-bigdata-u5/` a un repositorio GitHub (privado o público) y agrega como colaborador a **`hugofrancotr@gmail.com`**.
2. En Google Colab, abre `notebooks/Unidad_5_SIES_Pipeline_EndToEnd_Colab.ipynb`, actualiza la variable `REPO_URL` en la Celda 1 con la URL de tu repositorio y ejecuta **Entorno de ejecución → Ejecutar todas**.
3. Toma una captura de pantalla donde se observe la ejecución exitosa del flujo Prefect + PySpark (Celdas 2–3 y/o el Dashboard en Celda 5) y guárdala exactamente en esta ruta:

```text
docs/evidencias/colab_ejecucion_exitosa.png
```

4. Haz `git add docs/evidencias/colab_ejecucion_exitosa.png && git commit -m "docs: adjuntar evidencia ejecucion Google Colab" && git push`. El `README.md` ya enlaza directamente a esa ruta.
