"""Casos de uso de categorías. Sin Flask: depende solo del puerto de persistencia."""

from __future__ import annotations

from typing import Protocol

from eventpass_common.errors import ConflictError, NotFoundError
from eventpass_common.pagination import Page, PageRequest

from src.domain.estados import ACTIVO, INACTIVO
from src.features.categories.model import Category

DUPLICATE_NAME_MESSAGE = "Ya existe una categoría con ese nombre"


class CategoryRepository(Protocol):
    def list_page(self, page: PageRequest) -> Page[Category]: ...

    def find(self, category_id: int) -> Category | None: ...

    def name_taken(self, nombre: str, excluding_id: int | None) -> bool: ...

    def insert(self, nombre: str, estado: str, theme_key: str | None) -> Category: ...

    def update(self, category_id: int, values: dict[str, str | None]) -> Category | None: ...


class CategoryHandler:
    def __init__(self, repository: CategoryRepository) -> None:
        self._repository = repository

    def list(self, page: PageRequest) -> Page[Category]:
        return self._repository.list_page(page)

    def get(self, category_id: int) -> Category:
        category = self._repository.find(category_id)
        if category is None:
            raise NotFoundError("Categoría inexistente")
        return category

    def create(self, nombre: str, theme_key: str | None) -> Category:
        if self._repository.name_taken(nombre, None):
            raise ConflictError(DUPLICATE_NAME_MESSAGE)
        return self._repository.insert(nombre, ACTIVO, theme_key)

    def update(self, category_id: int, changes: dict[str, str | None]) -> Category:
        self.get(category_id)
        if "nombre" in changes and self._repository.name_taken(changes["nombre"], category_id):
            raise ConflictError(DUPLICATE_NAME_MESSAGE)
        updated = self._repository.update(category_id, changes)
        if updated is None:
            raise NotFoundError("Categoría inexistente")
        return updated

    def deactivate(self, category_id: int) -> None:
        """Baja lógica (RN-09): la fila permanece y puede seguir referenciándose."""
        self.update(category_id, {"estado": INACTIVO})
