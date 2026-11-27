"""Definiciones Core de las tablas propias de Compras (compras, detalle_compra).

Replican columnas y restricciones de la migración 20261126_0001_initial_schema (01_BaseDatos).
Alembic es la fuente de verdad del esquema. El tipo de entrada pertenece a Eventos: no hay FK.
"""

from __future__ import annotations

import sqlalchemy as sa

SCHEMA = "eventpass"

metadata = sa.MetaData(schema=SCHEMA)

compras = sa.Table(
    "compras",
    metadata,
    sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
    sa.Column("usuario_id", sa.BigInteger(), nullable=False),
    sa.Column("solicitud_id", sa.Uuid(), nullable=False),
    sa.Column("hash_solicitud", sa.String(64), nullable=False),
    sa.Column(
        "fecha",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
    sa.Column("descuento", sa.Numeric(12, 2), nullable=False),
    sa.Column("base_imponible", sa.Numeric(12, 2), nullable=False),
    sa.Column("iva", sa.Numeric(12, 2), nullable=False),
    sa.Column("total", sa.Numeric(12, 2), nullable=False),
    sa.Column("estado", sa.String(30), nullable=False),
    sa.Column("motivo_error", sa.String(300), nullable=True),
    sa.Column("lease_expira_at", sa.DateTime(timezone=True), nullable=True),
    sa.UniqueConstraint("usuario_id", "solicitud_id", name="uq_compras_usuario_solicitud"),
)

detalle_compra = sa.Table(
    "detalle_compra",
    metadata,
    sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
    sa.Column(
        "compra_id",
        sa.BigInteger(),
        sa.ForeignKey(f"{SCHEMA}.compras.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("tipo_entrada_id", sa.BigInteger(), nullable=False),
    sa.Column("evento_nombre", sa.String(150), nullable=False),
    sa.Column("tipo_nombre", sa.String(60), nullable=False),
    sa.Column("cantidad", sa.Integer(), nullable=False),
    sa.Column("precio_unitario", sa.Numeric(12, 2), nullable=False),
    sa.UniqueConstraint("compra_id", "tipo_entrada_id", name="uq_detalle_compra_compra_tipo"),
)
