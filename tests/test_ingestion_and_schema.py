"""Pruebas TDD de ingesta resiliente, schema drift, encoding y manejo de errores."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from src.exceptions import IngestionError, SchemaValidationError
from src.ingestion.ckan_ingestor import (
    MANIFEST_24M_SPECS,
    harmonize_csv_to_staging,
    ingest_24_months,
)


def test_manifest_has_24_distinct_consecutive_months_excluding_duplicate():
    assert len(MANIFEST_24M_SPECS) == 24
    months = [m for m, _ in MANIFEST_24M_SPECS]
    prefixes = [p for _, p in MANIFEST_24M_SPECS]
    assert months[0] == "2024-11"
    assert months[-1] == "2026-10"
    assert len(set(months)) == 24
    assert len(set(prefixes)) == 24
    # Recurso duplicado "OCTUBRE 2024" excluido explícitamente
    assert "9b317edd" not in prefixes


def test_harmonize_handles_cp850_cr_line_endings_and_prioridad_drift(tmp_path: Path):
    src = tmp_path / "raw_2024_11.csv"
    dst = tmp_path / "staging_2024_11.csv"

    # Simular schema drift real de 2024: PRIORIDAD FINAL, sin RECEPCION, CP850 y \r standalone
    payload = (
        "NUMERO_INCIDENTE;FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;LOCALIDAD;"
        "EDAD;UNIDAD;GENERO;TIPO_INCIDENTE;PRIORIDAD FINAL\r"
        "CRU-1;2024-11-01 10:15:00;10;engativá;25;Años;FEMENINO;Acompañamiento Evento;Alta\r"
        "CRU-2;02/11/2024 08:30;8;KENNEDY;30;Años;MASCULINO;HERIDO - HERIDOS ACCIDENTALES;2\r"
    ).encode("cp850")
    src.write_bytes(payload)

    audit = harmonize_csv_to_staging(src, dst, source_month="2024-11")
    assert audit.raw_rows == 2
    assert audit.encoding_detected == "cp850"
    assert "PRIORIDAD FINAL -> PRIORIDAD_FINAL" in audit.schema_drift_notes
    assert "Sin columna RECEPCION" in audit.schema_drift_notes
    assert "CR standalone -> LF" in audit.schema_drift_notes

    with dst.open("r", encoding="utf-8") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    assert rows[0] == [
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL",
        "CODIGO_LOCALIDAD",
        "TIPO_INCIDENTE",
        "PRIORIDAD_FINAL",
        "source_month",
    ]
    assert rows[1][2] == "Acompañamiento Evento"
    assert rows[1][3] == "Alta"
    assert rows[2][4] == "2024-11"


def test_harmonize_raises_schema_error_when_required_column_missing(tmp_path: Path):
    src = tmp_path / "bad.csv"
    src.write_text("NUMERO_INCIDENTE;FECHA_INICIO_DESPLAZAMIENTO_MOVIL\n1;2025-01-01\n", encoding="utf-8")
    with pytest.raises(SchemaValidationError):
        harmonize_csv_to_staging(src, tmp_path / "out.csv", source_month="2025-01")


def test_ingest_rejects_exact_duplicate_month_files(tmp_path: Path):
    raw_dir = tmp_path / "raw"
    staging_dir = tmp_path / "staging"
    gold_dir = tmp_path / "gold"
    raw_dir.mkdir()

    identical = (
        "FECHA_INICIO_DESPLAZAMIENTO_MOVIL;CODIGO_LOCALIDAD;TIPO_INCIDENTE;PRIORIDAD_FINAL\n"
        "2024-11-01 10:00:00;8;HERIDO - HERIDOS ACCIDENTALES;Alta\n"
    )
    (raw_dir / "SIES_2024-11.csv").write_text(identical, encoding="utf-8")
    (raw_dir / "SIES_2024-12.csv").write_text(identical, encoding="utf-8")

    with pytest.raises(IngestionError, match="Duplicado exacto"):
        ingest_24_months(
            raw_dir=raw_dir,
            staging_dir=staging_dir,
            gold_dir=gold_dir,
            u3_readonly_dir=tmp_path / "missing_u3",
            specs=[("2024-11", "p1"), ("2024-12", "p2")],
            allow_network=False,
        )
