"""Adaptador PostgreSQL de eventos: filtros parametrizados y escape de LIKE."""

from __future__ import annotations

from eventpass_common.errors import BadRequestError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from src.domain.estados import ACTIVO
from src.features.events.model import Event, EventFilters
from src.infrastructure.persistence.database import Database, fetch_page, is_foreign_key_violation
from src.infrastructure.persistence.tables import categorias, eventos

CATEGORY_REFERENCE_MESSAGE = "categoria_id no existe o está inactiva"
# '\' no sirve: ESCAPE '\\' es un literal de dos caracteres en PostgreSQL y falla.
LIKE_ESCAPE = "!"


def escape_like(text: str) -> str:
    """Escapa los comodines de LIKE y el propio carácter de escape."""
    return (
        text.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", LIKE_ESCAPE + "%")
        .replace("_", LIKE_ESCAPE + "_")
    )


def _to_event(row) -> Event:
    return Event(
        id=row.id,
        categoria_id=row.categoria_id,
        nombre=row.nombre,
        descripcion=row.descripcion,
        lugar=row.lugar,
        fecha=row.fecha,
        imagen_url=row.imagen_url,
        estado=row.estado,
        latitud=row.latitud,
        longitud=row.longitud,
    )


class PostgresEventRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def list_page(self, page: PageRequest, filters: EventFilters) -> Page[Event]:
        query = select(eventos)
        if filters.categoria_id is not None:
            query = query.where(eventos.c.categoria_id == filters.categoria_id)
        if filters.search is not None:
            pattern = f"%{escape_like(filters.search)}%"
            query = query.where(eventos.c.nombre.ilike(pattern, escape=LIKE_ESCAPE))
        with self._database.connect() as connection:
            return fetch_page(connection, query, eventos.c.id, page, _to_event)

    def find(self, event_id: int) -> Event | None:
        with self._database.connect() as connection:
            row = connection.execute(select(eventos).where(eventos.c.id == event_id)).first()
        return _to_event(row) if row is not None else None

    def active_category_exists(self, categoria_id: int) -> bool:
        query = select(categorias.c.id).where(
            categorias.c.id == categoria_id, categorias.c.estado == ACTIVO
        )
        with self._database.connect() as connection:
            return connection.execute(query.limit(1)).first() is not None

    def insert(self, values: dict) -> Event:
        statement = insert(eventos).values(**values).returning(eventos)
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).one()
        except IntegrityError as exc:
            if is_foreign_key_violation(exc):
                raise BadRequestError(CATEGORY_REFERENCE_MESSAGE) from exc
            raise
        return _to_event(row)

    def update(self, event_id: int, values: dict) -> Event | None:
        statement = (
            update(eventos).where(eventos.c.id == event_id).values(**values).returning(eventos)
        )
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).first()
        except IntegrityError as exc:
            if is_foreign_key_violation(exc):
                raise BadRequestError(CATEGORY_REFERENCE_MESSAGE) from exc
            raise
        return _to_event(row) if row is not None else None
