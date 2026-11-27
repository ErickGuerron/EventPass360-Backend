"""Definiciones Core de las tablas propias de Usuarios.

Replican columnas y restricciones de la migración 20261126_0001_initial_schema (01_BaseDatos).
Alembic es la fuente de verdad del esquema; este módulo solo describe lo que usa el servicio.
"""

from __future__ import annotations

import sqlalchemy as sa

SCHEMA = "eventpass"
_ESTADOS_GENERALES = ("ACTIVO", "INACTIVO")

metadata = sa.MetaData(schema=SCHEMA)

roles = sa.Table(
    "roles",
    metadata,
    sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
    sa.Column("nombre", sa.String(50), nullable=False),
    sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
    sa.UniqueConstraint("nombre", name="uq_roles_nombre"),
)

usuarios = sa.Table(
    "usuarios",
    metadata,
    sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
    sa.Column(
        "rol_id",
        sa.BigInteger(),
        sa.ForeignKey(f"{SCHEMA}.roles.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("nombre", sa.String(120), nullable=False),
    sa.Column("correo", sa.String(254), nullable=False),
    sa.Column("password_hash", sa.String(255), nullable=False),
    sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'ACTIVO'")),
    sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    ),
    sa.UniqueConstraint("correo", name="uq_usuarios_correo"),
    sa.CheckConstraint("correo = lower(correo)", name="ck_usuarios_correo_normalizado"),
    sa.CheckConstraint(
        "estado IN (" + ", ".join(f"'{estado}'" for estado in _ESTADOS_GENERALES) + ")",
        name="ck_usuarios_estado",
    ),
    sa.Index("ix_usuarios_rol_id", "rol_id"),
)
