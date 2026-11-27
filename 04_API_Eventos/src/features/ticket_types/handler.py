"""Casos de uso de tipos de entrada. Sin Flask ni SQL."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from eventpass_common.errors import BadRequestError, ConflictError, NotFoundError
from eventpass_common.pagination import Page, PageRequest

from src.features.ticket_types.model import TicketType

EVENT_REFERENCE_MESSAGE = "evento_id no existe o está inactivo"
DUPLICATE_TYPE_MESSAGE = "Ya existe ese tipo de entrada para el evento"


class TicketTypeRepository(Protocol):
    def list_page(self, page: PageRequest, evento_id: int | None) -> Page[TicketType]: ...

    def find(self, ticket_id: int) -> TicketType | None: ...

    def event_exists(self, evento_id: int) -> bool: ...

    def event_is_active(self, evento_id: int) -> bool: ...

    def type_taken(self, evento_id: int, tipo: str, excluding_id: int | None) -> bool: ...

    def insert(self, values: Mapping[str, Any]) -> TicketType: ...

    def update(self, ticket_id: int, values: Mapping[str, Any]) -> TicketType | None: ...

    def delete(self, ticket_id: int) -> bool: ...


class TicketTypeHandler:
    def __init__(self, repository: TicketTypeRepository) -> None:
        self._repository = repository

    def list(self, page: PageRequest, evento_id: int | None) -> Page[TicketType]:
        return self._repository.list_page(page, evento_id)

    def list_for_event(self, evento_id: int, page: PageRequest) -> Page[TicketType]:
        if not self._repository.event_exists(evento_id):
            raise NotFoundError("Evento inexistente")
        return self._repository.list_page(page, evento_id)

    def get(self, ticket_id: int) -> TicketType:
        ticket = self._repository.find(ticket_id)
        if ticket is None:
            raise NotFoundError("Tipo de entrada inexistente")
        return ticket

    def create(self, values: Mapping[str, Any]) -> TicketType:
        if not self._repository.event_is_active(values["evento_id"]):
            raise BadRequestError(EVENT_REFERENCE_MESSAGE)
        if self._repository.type_taken(values["evento_id"], values["tipo"], None):
            raise ConflictError(DUPLICATE_TYPE_MESSAGE)
        return self._repository.insert(values)

    def update(self, ticket_id: int, changes: Mapping[str, Any]) -> TicketType:
        current = self.get(ticket_id)
        if "tipo" in changes and self._repository.type_taken(
            current.evento_id, changes["tipo"], ticket_id
        ):
            raise ConflictError(DUPLICATE_TYPE_MESSAGE)
        updated = self._repository.update(ticket_id, changes)
        if updated is None:
            raise NotFoundError("Tipo de entrada inexistente")
        return updated

    def delete(self, ticket_id: int) -> None:
        """Borrado físico solo si la BD lo permite; las compras referenciadas dan 409."""
        self.get(ticket_id)
        if not self._repository.delete(ticket_id):
            raise NotFoundError("Tipo de entrada inexistente")
