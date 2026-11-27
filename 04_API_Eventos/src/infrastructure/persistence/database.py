"""Acceso transaccional a PostgreSQL del servicio Eventos.

Sin DATABASE_URL o con la base caída, las operaciones fallan como 503 controlado, nunca 500.
Las excepciones de dominio lanzadas dentro de una transacción provocan rollback completo.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TypeVar

from eventpass_common.errors import DependencyUnavailableError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import Row, Select, func, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.sql.elements import ColumnElement

T = TypeVar("T")
UNIQUE_VIOLATION = "23505"
FOREIGN_KEY_VIOLATION = "23503"


class Database:
    def __init__(self, engine: Engine | None) -> None:
        self._engine = engine

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        engine = self._require_engine()
        try:
            with engine.connect() as connection:
                yield connection
        except OperationalError as exc:
            raise DependencyUnavailableError() from exc

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        engine = self._require_engine()
        try:
            with engine.begin() as connection:
                yield connection
        except OperationalError as exc:
            raise DependencyUnavailableError() from exc

    def _require_engine(self) -> Engine:
        if self._engine is None:
            raise DependencyUnavailableError()
        return self._engine


def sqlstate(error: IntegrityError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


def is_unique_violation(error: IntegrityError) -> bool:
    return sqlstate(error) == UNIQUE_VIOLATION


def is_foreign_key_violation(error: IntegrityError) -> bool:
    return sqlstate(error) == FOREIGN_KEY_VIOLATION


def fetch_page(
    connection: Connection,
    query: Select,
    id_column: ColumnElement,
    page: PageRequest,
    to_entity: Callable[[Row], T],
) -> Page[T]:
    """Pagina con orden estable por id; el total se cuenta con la misma condición WHERE."""
    total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = connection.execute(
        query.order_by(id_column).limit(page.page_size).offset(page.offset)
    ).all()
    return Page(
        items=[to_entity(row) for row in rows],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )
