"""Adaptador PostgreSQL de tipos de entrada.

El borrado depende de la FK de detalle_compra (RESTRICT): si hay compras que referencian el tipo,
la BD rechaza el DELETE y aquí se traduce a 409 sin tocar la fila.
"""

from __future__ import annotations

from eventpass_common.errors import ConflictError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError

from src.domain.estados import ACTIVO
from src.features.ticket_types.model import TicketType
from src.infrastructure.persistence.database import (
    Database,
    fetch_page,
    is_foreign_key_violation,
    is_unique_violation,
)
from src.infrastructure.persistence.tables import eventos, tipos_entrada

DUPLICATE_TYPE_MESSAGE = "Ya existe ese tipo de entrada para el evento"
REFERENCED_MESSAGE = "El tipo de entrada tiene compras asociadas y no puede eliminarse"


def _to_ticket(row) -> TicketType:
    return TicketType(
        id=row.id,
        evento_id=row.evento_id,
        tipo=row.tipo,
        precio=row.precio,
        stock=row.stock,
    )


class PostgresTicketTypeRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def list_page(self, page: PageRequest, evento_id: int | None) -> Page[TicketType]:
        query = select(tipos_entrada)
        if evento_id is not None:
            query = query.where(tipos_entrada.c.evento_id == evento_id)
        with self._database.connect() as connection:
            return fetch_page(connection, query, tipos_entrada.c.id, page, _to_ticket)

    def find(self, ticket_id: int) -> TicketType | None:
        with self._database.connect() as connection:
            row = connection.execute(
                select(tipos_entrada).where(tipos_entrada.c.id == ticket_id)
            ).first()
        return _to_ticket(row) if row is not None else None

    def event_exists(self, evento_id: int) -> bool:
        return self._event_row(evento_id) is not None

    def event_is_active(self, evento_id: int) -> bool:
        return self._event_row(evento_id, active_only=True) is not None

    def type_taken(self, evento_id: int, tipo: str, excluding_id: int | None) -> bool:
        query = select(tipos_entrada.c.id).where(
            tipos_entrada.c.evento_id == evento_id, tipos_entrada.c.tipo == tipo
        )
        if excluding_id is not None:
            query = query.where(tipos_entrada.c.id != excluding_id)
        with self._database.connect() as connection:
            return connection.execute(query.limit(1)).first() is not None

    def insert(self, values: dict) -> TicketType:
        statement = insert(tipos_entrada).values(**values).returning(tipos_entrada)
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).one()
        except IntegrityError as exc:
            if is_unique_violation(exc):
                raise ConflictError(DUPLICATE_TYPE_MESSAGE) from exc
            raise
        return _to_ticket(row)

    def update(self, ticket_id: int, values: dict) -> TicketType | None:
        statement = (
            update(tipos_entrada)
            .where(tipos_entrada.c.id == ticket_id)
            .values(**values)
            .returning(tipos_entrada)
        )
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).first()
        except IntegrityError as exc:
            if is_unique_violation(exc):
                raise ConflictError(DUPLICATE_TYPE_MESSAGE) from exc
            raise
        return _to_ticket(row) if row is not None else None

    def delete(self, ticket_id: int) -> bool:
        statement = delete(tipos_entrada).where(tipos_entrada.c.id == ticket_id)
        try:
            with self._database.transaction() as connection:
                result = connection.execute(statement)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc):
                raise ConflictError(REFERENCED_MESSAGE) from exc
            raise
        return result.rowcount == 1

    def _event_row(self, evento_id: int, *, active_only: bool = False):
        query = select(eventos.c.id).where(eventos.c.id == evento_id)
        if active_only:
            query = query.where(eventos.c.estado == ACTIVO)
        with self._database.connect() as connection:
            return connection.execute(query.limit(1)).first()
