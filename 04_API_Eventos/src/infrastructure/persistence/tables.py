"""Tablas SQLAlchemy Core del servicio Eventos, replicadas de 01_BaseDatos (migración 0001).

Solo describen columnas y tipos que este servicio usa; el esquema lo gobierna Alembic.
Las restricciones (UNIQUE, FK, CHECK) viven en la base; este módulo no las redefine.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Identity,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

SCHEMA = "eventpass"
metadata = MetaData(schema=SCHEMA)


def _identity_pk() -> Column:
    return Column("id", BigInteger, Identity(), primary_key=True)


categorias = Table(
    "categorias",
    metadata,
    _identity_pk(),
    Column("nombre", String(80), nullable=False),
    Column("estado", String(20), nullable=False),
    Column("theme_key", String(40), nullable=True),
)

eventos = Table(
    "eventos",
    metadata,
    _identity_pk(),
    Column("categoria_id", BigInteger, nullable=False),
    Column("nombre", String(150), nullable=False),
    Column("descripcion", Text, nullable=False),
    Column("lugar", String(200), nullable=False),
    Column("fecha", DateTime(timezone=True), nullable=False),
    Column("imagen_url", String(500), nullable=True),
    Column("estado", String(20), nullable=False),
    Column("latitud", Numeric(9, 6), nullable=True),
    Column("longitud", Numeric(9, 6), nullable=True),
)

tipos_entrada = Table(
    "tipos_entrada",
    metadata,
    _identity_pk(),
    Column("evento_id", BigInteger, nullable=False),
    Column("tipo", String(60), nullable=False),
    Column("precio", Numeric(12, 2), nullable=False),
    Column("stock", Integer, nullable=False),
)

# created_at lo rellena el servidor (DEFAULT now()); no se mapea porque no se lee ni escribe.
stock_operaciones = Table(
    "stock_operaciones",
    metadata,
    _identity_pk(),
    Column("compra_id", BigInteger, nullable=False),
    Column("tipo_operacion", String(20), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("resultado", JSONB, nullable=True),
)
