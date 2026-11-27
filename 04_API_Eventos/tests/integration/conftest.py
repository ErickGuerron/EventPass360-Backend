"""Fixtures de integración contra PostgreSQL real (TEST_DATABASE_URL).

Requiere una base de pruebas desechable con el esquema de 01_BaseDatos ya aplicado (alembic
upgrade head). Sin la variable, todas las pruebas de este paquete se omiten con motivo explícito.
Cada prueba crea datos con un sufijo único y los borra en su teardown.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, delete, insert, inspect
from sqlalchemy.engine import Engine
from src.infrastructure.persistence.database import Database
from src.infrastructure.persistence.tables import (
    categorias,
    eventos,
    stock_operaciones,
    tipos_entrada,
)

from tests.integration.support import TEST_ADMIN_DATABASE_URL


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    database_engine = create_engine(TEST_ADMIN_DATABASE_URL, pool_size=5, max_overflow=5)
    schema_tables = set(inspect(database_engine).get_table_names(schema="eventpass"))
    if not {"categorias", "eventos", "tipos_entrada", "stock_operaciones"} <= schema_tables:
        database_engine.dispose()
        pytest.fail("El esquema eventpass no está preparado: ejecute alembic upgrade head")
    yield database_engine
    database_engine.dispose()


@pytest.fixture
def database(engine: Engine) -> Database:
    return Database(engine)


@pytest.fixture
def run_id() -> str:
    return uuid.uuid4().hex[:10]


@pytest.fixture
def compra_ids(engine: Engine) -> Iterator[list[int]]:
    """Compras usadas por la prueba; sus operaciones de stock se borran al terminar."""
    ids: list[int] = []
    yield ids
    if ids:
        with engine.begin() as connection:
            connection.execute(
                delete(stock_operaciones).where(stock_operaciones.c.compra_id.in_(ids))
            )


@pytest.fixture
def catalog(engine: Engine, run_id: str) -> Iterator[dict[str, int]]:
    """Categoría y evento ACTIVOS creados para la prueba y borrados en su teardown."""
    with engine.begin() as connection:
        categoria_id = connection.execute(
            insert(categorias)
            .values(nombre=f"cat-{run_id}", estado="ACTIVO")
            .returning(categorias.c.id)
        ).scalar_one()
        evento_id = connection.execute(
            insert(eventos)
            .values(
                categoria_id=categoria_id,
                nombre=f"evt-{run_id}",
                descripcion="",
                lugar="Estadio",
                fecha=dt.datetime(2026, 12, 1, 20, tzinfo=dt.timezone.utc),
                estado="ACTIVO",
            )
            .returning(eventos.c.id)
        ).scalar_one()
    yield {"categoria_id": categoria_id, "evento_id": evento_id}
    with engine.begin() as connection:
        connection.execute(delete(tipos_entrada).where(tipos_entrada.c.evento_id == evento_id))
        connection.execute(delete(eventos).where(eventos.c.id == evento_id))
        connection.execute(delete(categorias).where(categorias.c.id == categoria_id))
