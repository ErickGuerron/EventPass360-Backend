"""Esquema inicial de EventPass 360 (Fase 1): tablas propietarias y restricciones.

Propiedad lógica de tablas (requisitos §3 y §7):
- Usuarios: roles, usuarios.
- Eventos: categorias, eventos, tipos_entrada, stock_operaciones (extensión P de idempotencia).
- Promociones: promociones.
- Compras: compras, detalle_compra.
- Facturación: facturas.

Las FK entre propietarios son un compromiso aceptado de Fase 1 (§7). stock_operaciones no
referencia compras por FK porque la compra pertenece a otro propietario; el vínculo es lógico.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "eventpass"
ESTADOS_GENERALES = ("ACTIVO", "INACTIVO")
ESTADOS_COMPRA = (
    "PENDIENTE",
    "STOCK_DESCONTADO",
    "FACTURADA",
    "CONFIRMADA",
    "COMPENSACION_PENDIENTE",
    "FALLIDA",
    "ANULACION_PENDIENTE",
    "ANULADA",
)
ESTADOS_FACTURA = ("EMITIDA", "ANULADA")
TIPOS_OPERACION_STOCK = ("DESCUENTO", "REPOSICION")


def _in_check(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


def _identity_pk() -> sa.Column:
    return sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True)


def upgrade() -> None:
    # El esquema lo crea bootstrap.sql (administrador). CREATE SCHEMA IF NOT EXISTS exige
    # CREATE sobre la base de datos, que el rol de migración no debe tener.

    # Usuarios
    op.create_table(
        "roles",
        _identity_pk(),
        sa.Column("nombre", sa.String(50), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("nombre", name="uq_roles_nombre"),
        schema=SCHEMA,
    )
    op.create_table(
        "usuarios",
        _identity_pk(),
        sa.Column("rol_id", sa.BigInteger(), nullable=False),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("correo", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'ACTIVO'")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["rol_id"], [f"{SCHEMA}.roles.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("correo", name="uq_usuarios_correo"),
        sa.CheckConstraint("correo = lower(correo)", name="ck_usuarios_correo_normalizado"),
        sa.CheckConstraint(_in_check("estado", ESTADOS_GENERALES), name="ck_usuarios_estado"),
        schema=SCHEMA,
    )
    op.create_index("ix_usuarios_rol_id", "usuarios", ["rol_id"], schema=SCHEMA)

    # Eventos
    op.create_table(
        "categorias",
        _identity_pk(),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'ACTIVO'")),
        sa.UniqueConstraint("nombre", name="uq_categorias_nombre"),
        sa.CheckConstraint(_in_check("estado", ESTADOS_GENERALES), name="ck_categorias_estado"),
        schema=SCHEMA,
    )
    op.create_table(
        "eventos",
        _identity_pk(),
        sa.Column("categoria_id", sa.BigInteger(), nullable=False),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("lugar", sa.String(200), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("imagen_url", sa.String(500), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'ACTIVO'")),
        sa.ForeignKeyConstraint(["categoria_id"], [f"{SCHEMA}.categorias.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(_in_check("estado", ESTADOS_GENERALES), name="ck_eventos_estado"),
        schema=SCHEMA,
    )
    op.create_index("ix_eventos_categoria_id", "eventos", ["categoria_id"], schema=SCHEMA)
    op.create_index("ix_eventos_fecha", "eventos", ["fecha"], schema=SCHEMA)
    op.create_table(
        "tipos_entrada",
        _identity_pk(),
        sa.Column("evento_id", sa.BigInteger(), nullable=False),
        sa.Column("tipo", sa.String(60), nullable=False),
        sa.Column("precio", sa.Numeric(12, 2), nullable=False),
        sa.Column("stock", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["evento_id"], [f"{SCHEMA}.eventos.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("evento_id", "tipo", name="uq_tipos_entrada_evento_tipo"),
        sa.CheckConstraint("precio >= 0", name="ck_tipos_entrada_precio_no_negativo"),
        sa.CheckConstraint("stock >= 0", name="ck_tipos_entrada_stock_no_negativo"),
        schema=SCHEMA,
    )
    op.create_index("ix_tipos_entrada_evento_id", "tipos_entrada", ["evento_id"], schema=SCHEMA)
    op.create_table(
        "stock_operaciones",
        _identity_pk(),
        sa.Column("compra_id", sa.BigInteger(), nullable=False),
        sa.Column("tipo_operacion", sa.String(20), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("resultado", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("compra_id", "tipo_operacion", name="uq_stock_operaciones_compra_tipo"),
        sa.CheckConstraint(
            _in_check("tipo_operacion", TIPOS_OPERACION_STOCK),
            name="ck_stock_operaciones_tipo",
        ),
        schema=SCHEMA,
    )

    # Promociones: rangos activos sin solapamiento (RN-08, CP-17), exclusión en BD.
    op.create_table(
        "promociones",
        _identity_pk(),
        sa.Column("cantidad_min", sa.Integer(), nullable=False),
        sa.Column("cantidad_max", sa.Integer(), nullable=True),
        sa.Column("porcentaje", sa.Numeric(5, 2), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'ACTIVO'")),
        sa.CheckConstraint("cantidad_min >= 1", name="ck_promociones_minimo"),
        sa.CheckConstraint(
            "cantidad_max IS NULL OR cantidad_max >= cantidad_min",
            name="ck_promociones_maximo",
        ),
        sa.CheckConstraint(
            "porcentaje >= 0 AND porcentaje <= 100", name="ck_promociones_porcentaje"
        ),
        sa.CheckConstraint(_in_check("estado", ESTADOS_GENERALES), name="ck_promociones_estado"),
        schema=SCHEMA,
    )
    op.execute(
        f"""
        ALTER TABLE {SCHEMA}.promociones
        ADD CONSTRAINT ex_promociones_rangos_activos_sin_solape
        EXCLUDE USING gist (
            int4range(cantidad_min, COALESCE(cantidad_max, 2147483647), '[]') WITH &&
        )
        WHERE (estado = 'ACTIVO')
        """
    )

    # Compras
    op.create_table(
        "compras",
        _identity_pk(),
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
        sa.ForeignKeyConstraint(["usuario_id"], [f"{SCHEMA}.usuarios.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("usuario_id", "solicitud_id", name="uq_compras_usuario_solicitud"),
        sa.CheckConstraint("subtotal >= 0", name="ck_compras_subtotal"),
        sa.CheckConstraint("descuento >= 0", name="ck_compras_descuento"),
        sa.CheckConstraint("base_imponible >= 0", name="ck_compras_base"),
        sa.CheckConstraint("iva >= 0", name="ck_compras_iva"),
        sa.CheckConstraint("total >= 0", name="ck_compras_total"),
        sa.CheckConstraint(_in_check("estado", ESTADOS_COMPRA), name="ck_compras_estado"),
        schema=SCHEMA,
    )
    op.create_index("ix_compras_usuario_fecha", "compras", ["usuario_id", "fecha"], schema=SCHEMA)
    op.create_table(
        "detalle_compra",
        _identity_pk(),
        sa.Column("compra_id", sa.BigInteger(), nullable=False),
        sa.Column("tipo_entrada_id", sa.BigInteger(), nullable=False),
        sa.Column("evento_nombre", sa.String(150), nullable=False),
        sa.Column("tipo_nombre", sa.String(60), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(12, 2), nullable=False),
        sa.ForeignKeyConstraint(["compra_id"], [f"{SCHEMA}.compras.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["tipo_entrada_id"], [f"{SCHEMA}.tipos_entrada.id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("compra_id", "tipo_entrada_id", name="uq_detalle_compra_compra_tipo"),
        sa.CheckConstraint("cantidad > 0", name="ck_detalle_compra_cantidad"),
        sa.CheckConstraint("precio_unitario >= 0", name="ck_detalle_compra_precio"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_detalle_compra_tipo_entrada_id", "detalle_compra", ["tipo_entrada_id"], schema=SCHEMA
    )

    # Facturación: numeración por secuencia y documentos persistidos en bytea (§9, §10).
    op.execute(f"CREATE SEQUENCE {SCHEMA}.factura_numero_seq START 1")
    op.create_table(
        "facturas",
        _identity_pk(),
        sa.Column("compra_id", sa.BigInteger(), nullable=False),
        sa.Column("usuario_id", sa.BigInteger(), nullable=False),
        sa.Column("numero", sa.String(30), nullable=False),
        sa.Column(
            "fecha",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("xml", sa.LargeBinary(), nullable=False),
        sa.Column("pdf", sa.LargeBinary(), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default=sa.text("'EMITIDA'")),
        sa.ForeignKeyConstraint(["compra_id"], [f"{SCHEMA}.compras.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("compra_id", name="uq_facturas_compra"),
        sa.UniqueConstraint("numero", name="uq_facturas_numero"),
        sa.CheckConstraint(_in_check("estado", ESTADOS_FACTURA), name="ck_facturas_estado"),
        schema=SCHEMA,
    )
    op.create_index("ix_facturas_usuario_id", "facturas", ["usuario_id"], schema=SCHEMA)


def downgrade() -> None:
    # Reversible solo sobre base vacía o de prueba; nunca ejecutar en la base compartida.
    op.drop_table("facturas", schema=SCHEMA)
    op.execute(f"DROP SEQUENCE IF EXISTS {SCHEMA}.factura_numero_seq")
    op.drop_table("detalle_compra", schema=SCHEMA)
    op.drop_table("compras", schema=SCHEMA)
    op.drop_table("promociones", schema=SCHEMA)
    op.drop_table("stock_operaciones", schema=SCHEMA)
    op.drop_table("tipos_entrada", schema=SCHEMA)
    op.drop_table("eventos", schema=SCHEMA)
    op.drop_table("categorias", schema=SCHEMA)
    op.drop_table("usuarios", schema=SCHEMA)
    op.drop_table("roles", schema=SCHEMA)
