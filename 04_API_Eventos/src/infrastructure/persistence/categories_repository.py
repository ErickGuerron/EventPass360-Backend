"""Adaptador PostgreSQL de categorías. Ninguna regla de negocio: solo SQL parametrizado."""

from __future__ import annotations

from eventpass_common.errors import ConflictError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from src.features.categories.model import Category
from src.infrastructure.persistence.database import Database, fetch_page, is_unique_violation
from src.infrastructure.persistence.tables import categorias

NAME_TAKEN_MESSAGE = "Ya existe una categoría con ese nombre"


def _to_category(row) -> Category:
    return Category(id=row.id, nombre=row.nombre, estado=row.estado, theme_key=row.theme_key)


class PostgresCategoryRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def list_page(self, page: PageRequest) -> Page[Category]:
        with self._database.connect() as connection:
            return fetch_page(connection, select(categorias), categorias.c.id, page, _to_category)

    def find(self, category_id: int) -> Category | None:
        with self._database.connect() as connection:
            row = connection.execute(
                select(categorias).where(categorias.c.id == category_id)
            ).first()
        return _to_category(row) if row is not None else None

    def name_taken(self, nombre: str, excluding_id: int | None) -> bool:
        query = select(categorias.c.id).where(categorias.c.nombre == nombre)
        if excluding_id is not None:
            query = query.where(categorias.c.id != excluding_id)
        with self._database.connect() as connection:
            return connection.execute(query.limit(1)).first() is not None

    def insert(self, nombre: str, estado: str, theme_key: str | None) -> Category:
        statement = (
            insert(categorias)
            .values(nombre=nombre, estado=estado, theme_key=theme_key)
            .returning(categorias)
        )
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).one()
        except IntegrityError as exc:
            if is_unique_violation(exc):
                raise ConflictError(NAME_TAKEN_MESSAGE) from exc
            raise
        return _to_category(row)

    def update(self, category_id: int, values: dict[str, str | None]) -> Category | None:
        statement = (
            update(categorias)
            .where(categorias.c.id == category_id)
            .values(**values)
            .returning(categorias)
        )
        try:
            with self._database.transaction() as connection:
                row = connection.execute(statement).first()
        except IntegrityError as exc:
            if is_unique_violation(exc):
                raise ConflictError(NAME_TAKEN_MESSAGE) from exc
            raise
        return _to_category(row) if row is not None else None
