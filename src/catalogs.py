"""Catálogos de referencia (<1 MB) para Broadcast Joins y normalización semántica SIES 123."""
from __future__ import annotations

import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyspark.sql import DataFrame, SparkSession

LOCALIDADES: dict[int, str] = dict(
    enumerate(
        [
            "Usaquén",
            "Chapinero",
            "Santa Fe",
            "San Cristóbal",
            "Usme",
            "Tunjuelito",
            "Bosa",
            "Kennedy",
            "Fontibón",
            "Engativá",
            "Suba",
            "Barrios Unidos",
            "Teusaquillo",
            "Los Mártires",
            "Antonio Nariño",
            "Puente Aranda",
            "La Candelaria",
            "Rafael Uribe Uribe",
            "Ciudad Bolívar",
            "Sumapaz",
        ],
        start=1,
    )
)

# Mapa canónico de códigos y variantes textuales históricas (2024-2026) -> etiqueta U4
TIPO_ALIASES: dict[str, str] = {
    # Códigos SIES (prefijo antes de " - ")
    "HERIDO": "Heridos accidentales",
    "EVERES": "Evento respiratorio",
    "TRASTMENT": "Trastorno mental",
    "ENFERMO": "Enfermo",
    "INCONSCIEN": "Inconsciente o paro cardiorrespiratorio",
    "INTSUI": "Intento de suicidio",
    "CONVULSION": "Convulsión",
    "DOLTOR": "Dolor torácico",
    "ACV": "Accidente cerebrovascular",
    "AMESUI": "Amenaza de suicidio",
    "SINTOGASTR": "Síntomas gastrointestinales",
    "CAIALT": "Caída de altura",
    "PATGIN": "Patología ginecobstétrica",
    "INTOX": "Intoxicación",
    "VIOSEXUAL": "Violencia sexual",
    "MALTRATO": "Maltrato",
    "QUEMADURAS": "Quemaduras",
    "SANVAG": "Sangrado vaginal",
    "APOYO CRUE": "Apoyo CRUE",
    "ELECTROCUC": "Electrocución / rescate",
    "EVENTO NATURAL": "Evento natural",
    "ACCAVI": "Accidente de aviación",
    "ACOMPANAMIENTO A EVENTO": "Acompañamiento a evento",
    "ACOMPANAMIENTO EVENTO": "Acompañamiento a evento",
    "ACOMPANAMIENTO": "Acompañamiento a evento",
    # Nombres completos frecuentes en archivos 2024-2025 (sin prefijo)
    "HERIDOS ACCIDENTALES": "Heridos accidentales",
    "EVENTO RESPIRATORIO": "Evento respiratorio",
    "TRASTORNO MENTAL": "Trastorno mental",
    "INCONSCIENTE O PARO CARDIORRESPIRATORIO": "Inconsciente o paro cardiorrespiratorio",
    "INCONSCIENTE / PARO CARDIORRESPIRATORIO": "Inconsciente o paro cardiorrespiratorio",
    "INCONSCIENTE / PARO CARDIORESPIRATORIO": "Inconsciente o paro cardiorrespiratorio",
    "INCONSCIENTE": "Inconsciente o paro cardiorrespiratorio",
    "INTENTO DE SUICIDIO": "Intento de suicidio",
    "CONVULSIIN": "Convulsión",
    "RINA": "Riña",
    "ACCTRA": "Accidente de tránsito",
    "SOLICITUD DE APOYO": "Solicitud de apoyo",
    "DOLOR TORACICO": "Dolor torácico",
    "ACCIDENTE CEREBROVASCULAR": "Accidente cerebrovascular",
    "ACCIDENTE CEREBRO VASCULAR": "Accidente cerebrovascular",
    "AMENAZA DE SUICIDIO": "Amenaza de suicidio",
    "SINTOMAS GASTROINTESTINALES": "Síntomas gastrointestinales",
    "CAIDA DE ALTURA": "Caída de altura",
    "PATOLOGIA GINECOBSTETRICA": "Patología ginecobstétrica",
    "PATOLOGIA GINECO-OBSTETRICA": "Patología ginecobstétrica",
    "INTOXICACION": "Intoxicación",
    "VIOLENCIA SEXUAL": "Violencia sexual",
    "SANGRADO VAGINAL": "Sangrado vaginal",
    "ELECTROCUCION / RESCATE": "Electrocución / rescate",
    "ELECTROCUCION": "Electrocución / rescate",
    "ACCIDENTE DE AVIACION": "Accidente de aviación",
    "SIN_D": "Sin dato",
    "SIN DATO": "Sin dato",
    "N/A": "Sin dato",
    "#N/D": "Sin dato",
}

PRIORIDAD_ALIASES: dict[str, str] = {
    "CRITICA": "Crítica",
    "ALTA": "Alta",
    "ALTO": "Alta",
    "MEDIA": "Media",
    "BAJA": "Baja",
    "BAJO": "Baja",
    "1": "Código 1 (sin equivalencia)",
    "2": "Código 2 (sin equivalencia)",
    "3": "Código 3 (sin equivalencia)",
    "4": "Código 4 (sin equivalencia)",
    "SIN_D": "Sin dato",
    "SIN DATO": "Sin dato",
    "N/A": "Sin dato",
}


def normalize_key_str(texto: object) -> str:
    """Normaliza una cadena eliminando tildes, colapsando espacios y en mayúsculas."""
    if texto is None:
        return ""
    raw = str(texto).strip()
    if not raw:
        return ""
    clean = "".join(
        c for c in unicodedata.normalize("NFKD", raw) if not unicodedata.combining(c)
    )
    return " ".join(clean.upper().split())


def extract_tipo_key(texto: object) -> str:
    """Extrae la clave de cruce para TIPO_INCIDENTE (prefijo antes de ' - ' o texto completo)."""
    norm = normalize_key_str(texto)
    if not norm:
        return "SIN_D"
    if norm.startswith("ACOMPA"):
        return "ACOMPANAMIENTO A EVENTO"
    if " - " in norm:
        return norm.split(" - ", 1)[0].strip()
    if "-" in norm and norm.split("-", 1)[0].strip() in TIPO_ALIASES:
        return norm.split("-", 1)[0].strip()
    return norm


def build_dim_localidad(spark: SparkSession) -> DataFrame:
    """Construye tabla dimensional pequeña de localidades (20 filas) para Broadcast Join."""
    rows = [(int(cod), nombre) for cod, nombre in LOCALIDADES.items()]
    return spark.createDataFrame(rows, schema=["codigo_localidad", "localidad"])


def build_dim_tipo(spark: SparkSession) -> DataFrame:
    """Construye tabla dimensional pequeña de tipos de incidente para Broadcast Join."""
    rows = [(clave, etiqueta) for clave, etiqueta in TIPO_ALIASES.items()]
    return spark.createDataFrame(rows, schema=["tipo_clave_norm", "tipo"])


def build_dim_prioridad(spark: SparkSession) -> DataFrame:
    """Construye tabla dimensional pequeña de prioridades (sin inferir códigos 1-4)."""
    rows = [(clave, etiqueta) for clave, etiqueta in PRIORIDAD_ALIASES.items()]
    return spark.createDataFrame(rows, schema=["prioridad_clave_norm", "prioridad"])
