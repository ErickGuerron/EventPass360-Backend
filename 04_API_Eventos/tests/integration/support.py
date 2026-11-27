"""Ayudas de integración: marca de omisión, datos de prueba y lecturas directas de la BD."""

from __future__ import annotations

import os
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, insert, select
from sqlalchemy.engine import Engine
from src.infrastructure.persistence.tables import stock_operaciones, tipos_entrada

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
# Siembra y limpieza con el rol propietario; la app bajo prueba usa TEST_DATABASE_URL (su rol).
TEST_ADMIN_DATABASE_URL = os.environ.get("TEST_ADMIN_DATABASE_URL", "").strip() or TEST_DATABASE_URL
requires_database = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL no configurada: pruebas de integración omitidas",
)


def create_ticket(engine: Engine, evento_id: int, tipo: str, stock: int, precio: str = "25.00"):
    with engine.begin() as connection:
        return connection.execute(
            insert(tipos_entrada)
            .values(evento_id=evento_id, tipo=tipo, precio=Decimal(precio), stock=stock)
            .returning(tipos_entrada.c.id)
        ).scalar_one()


def read_stock(engine: Engine, ticket_id: int) -> int:
    with engine.connect() as connection:
        return connection.execute(
            select(tipos_entrada.c.stock).where(tipos_entrada.c.id == ticket_id)
        ).scalar_one()


def count_operations(engine: Engine, compra_id: int) -> int:
    with engine.connect() as connection:
        return connection.execute(
            select(func.count())
            .select_from(stock_operaciones)
            .where(stock_operaciones.c.compra_id == compra_id)
        ).scalar_one()


def new_compra_id() -> int:
    """Identificador lógico de compra; la BD no lo referencia por FK."""
    return uuid.uuid4().int % (10**12)
