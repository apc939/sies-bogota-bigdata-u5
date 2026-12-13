"""Fixtures compartidas para la suite TDD de Unidad 5."""
from __future__ import annotations

import pytest

from src.spark_pipeline.session import build_spark_session


@pytest.fixture(scope="session")
def spark_session():
    """SparkSession compartida para pruebas unitarias e integración."""
    spark = build_spark_session(app_name="SIES-U5-Tests", shuffle_partitions=4)
    yield spark
    spark.stop()
