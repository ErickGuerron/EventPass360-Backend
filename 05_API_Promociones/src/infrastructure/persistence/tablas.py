"""Tablas propias de Promociones, replicadas de 01_BaseDatos/migrations (esquema "eventpass").

Alembic es la fuente de verdad del esquema; este módulo no crea ni altera tablas.
La restricción EXCLUDE de rangos activos (ex_promociones_rangos_activos_sin_solape) existe en
la migración y no se declara aquí porque SQLAlchemy Core no la modela; el repositorio la
traduce a 409 cuando la base la rechaza.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Identity,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    text,
)

SCHEMA = "eventpass"

metadata = MetaData(schema=SCHEMA)

promociones = Table(
    "promociones",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("cantidad_min", Integer, nullable=False),
    Column("cantidad_max", Integer, nullable=True),
    Column("porcentaje", Numeric(5, 2), nullable=False),
    Column("estado", String(20), nullable=False, server_default=text("'ACTIVO'")),
    CheckConstraint("cantidad_min >= 1", name="ck_promociones_minimo"),
    CheckConstraint(
        "cantidad_max IS NULL OR cantidad_max >= cantidad_min", name="ck_promociones_maximo"
    ),
    CheckConstraint("porcentaje >= 0 AND porcentaje <= 100", name="ck_promociones_porcentaje"),
    CheckConstraint("estado IN ('ACTIVO', 'INACTIVO')", name="ck_promociones_estado"),
)
