"""Corrige la restricción de rangos activos de promociones (revisión correctiva).

La versión 0001 usaba int4range(min, COALESCE(max, 2147483647), '[]'). PostgreSQL normaliza
los rangos con límite superior inclusivo sumando 1, y 2147483647 + 1 desborda int4: toda
promoción sin máximo (p. ej. "10 o más") fallaba al insertarse. Esta revisión sustituye la
expresión por int8range con límite superior exclusivo; un máximo nulo queda como ilimitado.

Revision ID: 0002_fix_promociones_exclusion
Revises: 0001_initial_schema
Create Date: 2026-11-27
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002_fix_promociones_exclusion"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "eventpass"
CONSTRAINT = "ex_promociones_rangos_activos_sin_solape"


def upgrade() -> None:
    op.execute(f"ALTER TABLE {SCHEMA}.promociones DROP CONSTRAINT IF EXISTS {CONSTRAINT}")
    op.execute(
        f"""
        ALTER TABLE {SCHEMA}.promociones
        ADD CONSTRAINT {CONSTRAINT}
        EXCLUDE USING gist (
            int8range(cantidad_min::bigint, cantidad_max::bigint + 1, '[)') WITH &&
        )
        WHERE (estado = 'ACTIVO')
        """
    )


def downgrade() -> None:
    # Reversible: restaura la expresión de 0001 (con el defecto de desbordamiento conocido).
    op.execute(f"ALTER TABLE {SCHEMA}.promociones DROP CONSTRAINT IF EXISTS {CONSTRAINT}")
    op.execute(
        f"""
        ALTER TABLE {SCHEMA}.promociones
        ADD CONSTRAINT {CONSTRAINT}
        EXCLUDE USING gist (
            int4range(cantidad_min, COALESCE(cantidad_max, 2147483647), '[]') WITH &&
        )
        WHERE (estado = 'ACTIVO')
        """
    )
