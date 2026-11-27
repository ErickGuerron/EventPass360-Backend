"""Casos de uso de eventos. Sin Flask: la categoría referenciada debe existir y estar ACTIVO."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from eventpass_common.errors import BadRequestError, NotFoundError
from eventpass_common.pagination import Page, PageRequest

from src.domain.estados import INACTIVO
from src.features.events.model import Event, EventFilters

CATEGORY_REFERENCE_MESSAGE = "categoria_id no existe o está inactiva"


class EventRepository(Protocol):
    def list_page(self, page: PageRequest, filters: EventFilters) -> Page[Event]: ...

    def find(self, event_id: int) -> Event | None: ...

    def active_category_exists(self, categoria_id: int) -> bool: ...

    def insert(self, values: Mapping[str, Any]) -> Event: ...

    def update(self, event_id: int, values: Mapping[str, Any]) -> Event | None: ...


class EventHandler:
    def __init__(self, repository: EventRepository) -> None:
        self._repository = repository

    def list(self, page: PageRequest, filters: EventFilters) -> Page[Event]:
        return self._repository.list_page(page, filters)

    def get(self, event_id: int) -> Event:
        event = self._repository.find(event_id)
        if event is None:
            raise NotFoundError("Evento inexistente")
        return event

    def create(self, values: Mapping[str, Any]) -> Event:
        self._require_active_category(values["categoria_id"])
        return self._repository.insert(values)

    def update(self, event_id: int, changes: Mapping[str, Any]) -> Event:
        self.get(event_id)
        if "categoria_id" in changes:
            self._require_active_category(changes["categoria_id"])
        updated = self._repository.update(event_id, changes)
        if updated is None:
            raise NotFoundError("Evento inexistente")
        return updated

    def deactivate(self, event_id: int) -> None:
        """Baja lógica: el evento permanece para preservar historial (RN-09)."""
        self.update(event_id, {"estado": INACTIVO})

    def _require_active_category(self, categoria_id: int) -> None:
        if not self._repository.active_category_exists(categoria_id):
            raise BadRequestError(CATEGORY_REFERENCE_MESSAGE)
