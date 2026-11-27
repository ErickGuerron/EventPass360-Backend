"""Fixtures de integración con PostgreSQL real.

TEST_DATABASE_URL debe apuntar a una base de PRUEBAS con el esquema de EventPass 360 preparado
(Alembic en base desechable). Nunca apuntarla a la base compartida: estas pruebas vacían la tabla
promociones antes y después de cada caso.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip() or None
# Siembra y limpieza con el rol propietario; la app bajo prueba usa TEST_DATABASE_URL (su rol).
TEST_ADMIN_DATABASE_URL = os.environ.get("TEST_ADMIN_DATABASE_URL", "").strip() or TEST_DATABASE_URL
SKIP_SIN_BASE = "TEST_DATABASE_URL no configurada: se requiere una base de pruebas con el esquema"

# Tramos del requisito RN-02 (1–2 = 0 %; 3–4 = 5 %; 5–9 = 10 %; 10 o más = 15 %).
TRAMOS_RN02 = (
    (1, 2, Decimal("0")),
    (3, 4, Decimal("5")),
    (5, 9, Decimal("10")),
    (10, None, Decimal("15")),
)


@pytest.fixture(scope="module")
def motor_bd() -> Iterator[Engine]:
    engine = create_engine(TEST_ADMIN_DATABASE_URL, pool_size=2, max_overflow=0)
    yield engine
    engine.dispose()


@pytest.fixture
def base_limpia(motor_bd: Engine) -> Iterator[Engine]:
    with motor_bd.begin() as conn:
        conn.execute(text("DELETE FROM eventpass.promociones"))
    yield motor_bd
    with motor_bd.begin() as conn:
        conn.execute(text("DELETE FROM eventpass.promociones"))


def sembrar_tramos_rn02(engine: Engine) -> list[int]:
    """Inserta los cuatro tramos de RN-02 y devuelve sus ids en el orden de TRAMOS_RN02."""
    ids: list[int] = []
    with engine.begin() as conn:
        for minimo, maximo, porcentaje in TRAMOS_RN02:
            fila_id = conn.execute(
                text(
                    "INSERT INTO eventpass.promociones (cantidad_min, cantidad_max, porcentaje, "
                    "estado) VALUES (:minimo, :maximo, :porcentaje, 'ACTIVO') RETURNING id"
                ),
                {"minimo": minimo, "maximo": maximo, "porcentaje": porcentaje},
            ).scalar_one()
            ids.append(int(fila_id))
    return ids
