"""Añade latitud y longitud a eventos para ubicarlos en el mapa.

Ambas columnas son opcionales, pero van juntas: un evento tiene las dos o ninguna. Los rangos
se validan en la base (latitud en [-90, 90], longitud en [-180, 180]).

Revision ID: 0004_evento_coordenadas
Revises: 0003_categoria_theme_key
Create Date: 2026-11-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_evento_coordenadas"
down_revision: str | None = "0003_categoria_theme_key"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "eventpass"
TABLE = "eventos"
PAIR_CONSTRAINT = "ck_eventos_coordenadas_completas"
LATITUDE_CONSTRAINT = "ck_eventos_latitud_rango"
LONGITUDE_CONSTRAINT = "ck_eventos_longitud_rango"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("latitud", sa.Numeric(9, 6), nullable=True), schema=SCHEMA)
    op.add_column(TABLE, sa.Column("longitud", sa.Numeric(9, 6), nullable=True), schema=SCHEMA)
    op.create_check_constraint(
        LATITUDE_CONSTRAINT,
        TABLE,
        "latitud IS NULL OR latitud BETWEEN -90 AND 90",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        LONGITUDE_CONSTRAINT,
        TABLE,
        "longitud IS NULL OR longitud BETWEEN -180 AND 180",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        PAIR_CONSTRAINT,
        TABLE,
        "(latitud IS NULL) = (longitud IS NULL)",
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(PAIR_CONSTRAINT, TABLE, schema=SCHEMA, type_="check")
    op.drop_constraint(LONGITUDE_CONSTRAINT, TABLE, schema=SCHEMA, type_="check")
    op.drop_constraint(LATITUDE_CONSTRAINT, TABLE, schema=SCHEMA, type_="check")
    op.drop_column(TABLE, "longitud", schema=SCHEMA)
    op.drop_column(TABLE, "latitud", schema=SCHEMA)
