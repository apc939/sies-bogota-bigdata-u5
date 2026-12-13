"""Módulo de ingesta resiliente para los 24 meses reales del SIES 123 Bogotá."""
from __future__ import annotations

import csv
import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from src.config import GOLD_DIR, RAW_DIR, STAGING_DIR, U3_RAW_READONLY_DIR, ensure_directories
from src.exceptions import IngestionError, SchemaValidationError, get_logger

logger = get_logger(__name__)

CKAN_PACKAGE_SHOW_URL = (
    "https://datosabiertos.bogota.gov.co/api/3/action/package_show"
    "?id=llamadas-de-urgencias-y-emergencias-que-ingresan-a-traves-de-la-linea-123"
)

# 24 meses reales consecutivos (2024-11 a 2026-10).
# Nota de auditoría CKAN: el recurso 9b317edd ("OCTUBRE 2024") apunta erróneamente a
# llamadas_123_noviembre_2024.csv, por lo que se excluye explícitamente para evitar duplicidad.
MANIFEST_24M_SPECS: list[tuple[str, str]] = [
    ("2024-11", "9b049035"),
    ("2024-12", "de7ecbce"),
    ("2025-01", "336e467e"),
    ("2025-02", "75bfeee8"),
    ("2025-03", "f9e22870"),
    ("2025-04", "9867ba1a"),
    ("2025-05", "a71dc0c9"),
    ("2025-06", "15b8faf8"),
    ("2025-07", "fa221f24"),
    ("2025-08", "d164dfcc"),
    ("2025-09", "8271e353"),
    ("2025-10", "9b5c7c88"),
    ("2025-11", "10a8de48"),
    ("2025-12", "ec265b8a"),
    ("2026-01", "7fe6ef19"),
    ("2026-02", "23e406bd"),
    ("2026-03", "0064be65"),
    ("2026-04", "af4ea695"),
    ("2026-05", "1cc2aefb"),
    ("2026-06", "04a15ba0"),
    ("2026-07", "e2b98357"),
    ("2026-08", "a79acb9e"),
    ("2026-09", "39f0e478"),
    ("2026-10", "348c4abb"),
]

REQUIRED_COLUMNS = [
    "FECHA_INICIO_DESPLAZAMIENTO_MOVIL",
    "CODIGO_LOCALIDAD",
    "TIPO_INCIDENTE",
    "PRIORIDAD_FINAL",
]

COLUMN_ALIASES = {
    "PRIORIDAD FINAL": "PRIORIDAD_FINAL",
    "PRIORIDAD": "PRIORIDAD_FINAL",
}


@dataclass
class FileAuditRecord:
    month: str
    resource_prefix: str
    origin: str
    raw_path: str
    staging_path: str
    sha256: str
    raw_bytes: int
    raw_rows: int
    encoding_detected: str
    delimiter_detected: str
    original_columns: list[str]
    schema_drift_notes: list[str]


def compute_sha256(path: Path) -> str:
    """Calcula hash SHA-256 en streaming."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_csv_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """Decodifica CSVs históricos detectando UTF-8-SIG, UTF-8, CP850 (DOS) o Latin-1."""
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return raw_bytes.decode("utf-8-sig"), "utf-8-sig"
    try:
        text = raw_bytes.decode("utf-8")
        return text, "utf-8"
    except UnicodeDecodeError:
        pass

    # Detectar CP850 típico de 2024 (¤ = ñ, \xa0 = á, \x82 = é, \xa1 = í, \xa2 = ó, \xa3 = ú)
    if any(marker in raw_bytes for marker in (b"\xa4", b"\xa5", b"A\xa4os", b"engativ\xa0")):
        return raw_bytes.decode("cp850", errors="replace"), "cp850"
    return raw_bytes.decode("latin-1", errors="replace"), "latin-1"


def detect_delimiter(header_line: str) -> str:
    """Detecta delimitador principal entre ';' y ','."""
    return ";" if header_line.count(";") >= header_line.count(",") else ","


def _normalize_header_name(col: str) -> str:
    cleaned = col.replace("\ufeff", "").strip().upper()
    cleaned = " ".join(cleaned.split())
    return COLUMN_ALIASES.get(cleaned, cleaned)


def harmonize_csv_to_staging(
    src_path: Path,
    dst_path: Path,
    source_month: str,
    resource_prefix: str = "local",
    origin: str = "local",
) -> FileAuditRecord:
    """Normaliza encoding, saltos de línea y schema drift proyectando solo 4 columnas."""
    try:
        raw_bytes = src_path.read_bytes()
    except OSError as exc:
        raise IngestionError(f"No fue posible leer el archivo fuente {src_path}: {exc}") from exc

    if not raw_bytes.strip():
        raise SchemaValidationError(f"Archivo vacío detectado en {src_path}")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    text, encoding = decode_csv_bytes(raw_bytes)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = text.splitlines()
    if not lines:
        raise SchemaValidationError(f"CSV sin cabecera en {src_path}")

    delimiter = detect_delimiter(lines[0])
    reader = csv.reader(lines, delimiter=delimiter)
    try:
        raw_header = next(reader)
    except StopIteration as exc:
        raise SchemaValidationError(f"CSV sin fila de encabezado en {src_path}") from exc

    normalized_header = [_normalize_header_name(col) for col in raw_header]
    drift_notes: list[str] = []
    if any(col.strip().upper() == "PRIORIDAD FINAL" for col in raw_header):
        drift_notes.append("PRIORIDAD FINAL -> PRIORIDAD_FINAL")
    if "RECEPCION" not in normalized_header:
        drift_notes.append("Sin columna RECEPCION")
    if encoding != "utf-8":
        drift_notes.append(f"Encoding {encoding} -> utf-8")
    if b"\r\n" not in raw_bytes and b"\r" in raw_bytes:
        drift_notes.append("CR standalone -> LF")

    missing = [col for col in REQUIRED_COLUMNS if col not in normalized_header]
    if missing:
        raise SchemaValidationError(
            f"Faltan columnas requeridas en {src_path.name}: {missing}. Detectadas: {normalized_header}"
        )

    col_indices = [normalized_header.index(col) for col in REQUIRED_COLUMNS]
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0
    with dst_path.open("w", encoding="utf-8", newline="") as out_fh:
        writer = csv.writer(out_fh, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writerow([*REQUIRED_COLUMNS, "source_month"])
        for row in reader:
            if not row or not any(cell.strip() for cell in row):
                continue
            projected = [row[idx].strip() if idx < len(row) else "" for idx in col_indices]
            writer.writerow([*projected, source_month])
            row_count += 1

    return FileAuditRecord(
        month=source_month,
        resource_prefix=resource_prefix,
        origin=origin,
        raw_path=str(src_path),
        staging_path=str(dst_path),
        sha256=sha256,
        raw_bytes=len(raw_bytes),
        raw_rows=row_count,
        encoding_detected=encoding,
        delimiter_detected=delimiter,
        original_columns=[c.replace("\ufeff", "").strip() for c in raw_header],
        schema_drift_notes=drift_notes,
    )


def fetch_ckan_resource_urls(timeout: int = 30, retries: int = 3) -> dict[str, dict[str, str]]:
    """Consulta la API CKAN de Datos Abiertos Bogotá y mapea prefijos ID -> metadata."""
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                CKAN_PACKAGE_SHOW_URL,
                headers={"User-Agent": "SIES-BigData-U5/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            resources = payload.get("result", {}).get("resources", [])
            return {
                r["id"][:8]: {"id": r["id"], "name": r.get("name", ""), "url": r["url"]}
                for r in resources
                if r.get("id") and r.get("url")
            }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            logger.warning("Intento %s/%s fallido consultando CKAN: %s", attempt, retries, exc)
            time.sleep(min(2 * attempt, 5))
    raise IngestionError(f"No se pudo consultar catálogo CKAN tras {retries} intentos: {last_err}")


def download_file_with_retry(url: str, dest: Path, timeout: int = 60, retries: int = 3) -> None:
    """Descarga un archivo CSV de forma atómica con reintentos exponenciales."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(".tmp")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SIES-BigData-U5/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                content = resp.read()
            if not content or len(content) < 100:
                raise IngestionError(f"Descarga incompleta desde {url} ({len(content)} bytes)")
            tmp_path.write_bytes(content)
            tmp_path.replace(dest)
            return
        except (urllib.error.URLError, TimeoutError, OSError, IngestionError) as exc:
            last_err = exc
            logger.warning("Reintento %s/%s descargando %s: %s", attempt, retries, dest.name, exc)
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            time.sleep(min(2 * attempt, 6))
    raise IngestionError(f"Error descargando {url} hacia {dest}: {last_err}")


def ingest_24_months(
    raw_dir: Path | None = None,
    staging_dir: Path | None = None,
    gold_dir: Path | None = None,
    u3_readonly_dir: Path | None = None,
    specs: Iterable[tuple[str, str]] = MANIFEST_24M_SPECS,
    allow_network: bool = True,
) -> list[FileAuditRecord]:
    """Ingesta y armoniza los 24 meses reales verificando integridad SHA-256 sin duplicados."""
    ensure_directories()
    raw_dir = raw_dir or RAW_DIR
    staging_dir = staging_dir or STAGING_DIR
    gold_dir = gold_dir or GOLD_DIR
    u3_dir = u3_readonly_dir if u3_readonly_dir is not None else U3_RAW_READONLY_DIR

    raw_dir.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)

    spec_list = list(specs)
    ckan_map: dict[str, dict[str, str]] | None = None
    audit_records: list[FileAuditRecord] = []
    seen_hashes: dict[str, str] = {}

    for month, prefix in spec_list:
        local_raw = raw_dir / f"SIES_{month}.csv"
        u3_candidate = u3_dir / f"SIES_{month}.csv"
        origin = "raw_cache"

        if local_raw.exists() and local_raw.stat().st_size > 0:
            src_path = local_raw
            origin = "raw_cache"
        elif u3_candidate.exists() and u3_candidate.stat().st_size > 0:
            # Lectura en modo solo-lectura de U3 sin copiar ni alterar archivos de U3
            src_path = u3_candidate
            origin = "u3_readonly"
        else:
            if not allow_network:
                raise IngestionError(
                    f"Falta el archivo {local_raw.name} y la descarga de red está deshabilitada."
                )
            if ckan_map is None:
                ckan_map = fetch_ckan_resource_urls()
            if prefix not in ckan_map:
                raise IngestionError(
                    f"El recurso CKAN {prefix} para el mes {month} no aparece en el catálogo."
                )
            url = ckan_map[prefix]["url"]
            logger.info("Descargando mes %s (%s) desde Datos Abiertos Bogotá...", month, prefix)
            download_file_with_retry(url, local_raw)
            src_path = local_raw
            origin = f"ckan:{prefix}"

        dst_staging = staging_dir / f"SIES_{month}.csv"
        record = harmonize_csv_to_staging(
            src_path=src_path,
            dst_path=dst_staging,
            source_month=month,
            resource_prefix=prefix,
            origin=origin,
        )

        if record.sha256 in seen_hashes:
            prev_month = seen_hashes[record.sha256]
            raise IngestionError(
                f"Duplicado exacto de archivo detectado entre {prev_month} y {month} "
                f"(SHA-256={record.sha256[:12]})."
            )
        seen_hashes[record.sha256] = month
        audit_records.append(record)

    manifest_path = gold_dir / "manifest_24m.json"
    manifest_payload = {
        "total_months": len(audit_records),
        "total_raw_rows": sum(r.raw_rows for r in audit_records),
        "total_raw_bytes": sum(r.raw_bytes for r in audit_records),
        "excluded_ckan_duplicate": {
            "resource_prefix": "9b317edd",
            "ckan_title": "LLAMADAS DE URGENCIAS Y EMERGENCIAS LINEA 123 - SALUD OCTUBRE 2024",
            "reason": "El recurso apunta erróneamente a llamadas_123_noviembre_2024.csv.",
        },
        "files": [asdict(r) for r in audit_records],
    }
    manifest_path.write_text(json.dumps(manifest_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(
        "Ingesta y armonización completadas: %s meses, %s filas crudas.",
        manifest_payload["total_months"],
        f"{manifest_payload['total_raw_rows']:,}",
    )
    return audit_records
