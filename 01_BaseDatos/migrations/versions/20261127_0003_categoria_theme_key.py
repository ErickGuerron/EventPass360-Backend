"""Añade theme_key a categorías para el tema visual por categoría.

Columna opcional: NULL significa paleta neutral en el frontend. Los valores admitidos son
los cuatro temas de EventPass360; cualquier otro se rechaza en la base de datos.

Revision ID: 0003_categoria_theme_key
Revises: 0002_fix_promociones_exclusion
Create Date: 2026-11-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_categoria_theme_key"
down_revision: str | None = "0002_fix_promociones_exclusion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "eventpass"
THEME_KEYS = ("electric_night", "sunset_horizon", "hyper_lime_pulse", "holographic_vapor")
CONSTRAINT = "ck_categorias_theme_key"


def _in_check(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


def upgrade() -> None:
    op.add_column(
        "categorias",
        sa.Column("theme_key", sa.String(length=40), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        CONSTRAINT,
        "categorias",
        f"theme_key IS NULL OR {_in_check('theme_key', THEME_KEYS)}",
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "categorias", schema=SCHEMA, type_="check")
    op.drop_column("categorias", "theme_key", schema=SCHEMA)
