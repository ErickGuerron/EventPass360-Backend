"""Adaptador PostgreSQL del stock: primitivas dentro de una transacción que coordina el caso de uso.

No decide reglas de negocio: el caso de uso (features/stock/handler.py) decide qué hacer y esta
clase solo lo ejecuta con SQL parametrizado sobre la transacción abierta.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection

from src.features.stock.model import StoredOperation
from src.infrastructure.persistence.database import Database
from src.infrastructure.persistence.tables import stock_operaciones, tipos_entrada

OPERATION_KEY_CONSTRAINT = "uq_stock_operaciones_compra_tipo"


class PostgresStockTransaction:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def insert_operation(self, compra_id: int, tipo: str, payload: dict[str, Any]) -> int | None:
        statement = (
            pg_insert(stock_operaciones)
            .values(compra_id=compra_id, tipo_operacion=tipo, payload=payload)
            .on_conflict_do_nothing(constraint=OPERATION_KEY_CONSTRAINT)
            .returning(stock_operaciones.c.id)
        )
        row = self._connection.execute(statement).first()
        return row.id if row is not None else None

    def find_operation(self, compra_id: int, tipo: str) -> StoredOperation | None:
        row = self._connection.execute(
            select(stock_operaciones).where(
                stock_operaciones.c.compra_id == compra_id,
                stock_operaciones.c.tipo_operacion == tipo,
            )
        ).first()
        if row is None:
            return None
        return StoredOperation(
            id=row.id,
            compra_id=row.compra_id,
            tipo=row.tipo_operacion,
            payload=row.payload,
            resultado=row.resultado,
        )

    def lock_tickets(self, ids: Sequence[int]) -> set[int]:
        statement = (
            select(tipos_entrada.c.id)
            .where(tipos_entrada.c.id.in_(list(ids)))
            .order_by(tipos_entrada.c.id)
            .with_for_update()
        )
        return {row.id for row in self._connection.execute(statement)}

    def adjust_stock(self, ticket_id: int, delta: int) -> int | None:
        statement = (
            update(tipos_entrada)
            .where(
                tipos_entrada.c.id == ticket_id,
                tipos_entrada.c.stock + delta >= 0,
            )
            .values(stock=tipos_entrada.c.stock + delta)
            .returning(tipos_entrada.c.stock)
        )
        row = self._connection.execute(statement).first()
        return row.stock if row is not None else None

    def save_result(self, operation_id: int, resultado: dict[str, Any]) -> None:
        self._connection.execute(
            update(stock_operaciones)
            .where(stock_operaciones.c.id == operation_id)
            .values(resultado=resultado)
        )


class PostgresStockUnitOfWork:
    def __init__(self, database: Database) -> None:
        self._database = database

    @contextmanager
    def transaction(self) -> Iterator[PostgresStockTransaction]:
        with self._database.transaction() as connection:
            yield PostgresStockTransaction(connection)
