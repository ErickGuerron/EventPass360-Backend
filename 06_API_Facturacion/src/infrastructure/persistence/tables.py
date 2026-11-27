"""Tablas SQLAlchemy Core propias de Facturación (esquema eventpass).

Replican las columnas y restricciones de 01_BaseDatos/migrations (Alembic es la fuente de verdad).
Solo se usan para consultas y escrituras; este módulo no crea ni altera objetos del esquema.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    MetaData,
    Sequence,
    String,
    Table,
    text,
)

SCHEMA = "eventpass"
metadata = MetaData(schema=SCHEMA)

FACTURA_NUMERO_SEQ = Sequence("factura_numero_seq", metadata=metadata, schema=SCHEMA)

facturas = Table(
    "facturas",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column(
        "compra_id",
        BigInteger,
        ForeignKey(f"{SCHEMA}.compras.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    ),
    Column("usuario_id", BigInteger, nullable=False),
    Column("numero", String(30), nullable=False, unique=True),
    Column("fecha", DateTime(timezone=True), nullable=False),
    Column("xml", LargeBinary, nullable=False),
    Column("pdf", LargeBinary, nullable=False),
    Column("estado", String(20), nullable=False, server_default=text("'EMITIDA'")),
    CheckConstraint("estado IN ('EMITIDA', 'ANULADA')", name="ck_facturas_estado"),
)
Index("ix_facturas_usuario_id", facturas.c.usuario_id)
