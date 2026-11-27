"""Dobles en memoria de los puertos de persistencia, con las restricciones de la BD emuladas.

Reproducen UNIQUE, FK RESTRICT y CHECK stock >= 0, y revierten el estado completo ante error,
como lo haría una transacción PostgreSQL. Sirven para probar reglas sin red ni base de datos.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field

from eventpass_common.errors import ConflictError
from eventpass_common.pagination import Page, PageRequest
from src.bootstrap import Repositories
from src.features.categories.model import Category
from src.features.events.model import Event, EventFilters
from src.features.stock.model import StoredOperation
from src.features.ticket_types.model import TicketType


def _slice(rows: Sequence, page: PageRequest) -> Page:
    items = list(rows)
    window = items[page.offset : page.offset + page.page_size]
    return Page(items=window, total=len(items), page=page.page, page_size=page.page_size)


@dataclass
class FakeCategories:
    rows: dict[int, Category] = field(default_factory=dict)
    next_id: int = 1

    def list_page(self, page: PageRequest) -> Page[Category]:
        return _slice(sorted(self.rows.values(), key=lambda c: c.id), page)

    def find(self, category_id: int) -> Category | None:
        return self.rows.get(category_id)

    def name_taken(self, nombre: str, excluding_id: int | None) -> bool:
        return any(c.nombre == nombre and c.id != excluding_id for c in self.rows.values())

    def insert(self, nombre: str, estado: str, theme_key: str | None = None) -> Category:
        if self.name_taken(nombre, None):
            raise ConflictError("Ya existe una categoría con ese nombre")
        created = Category(id=self.next_id, nombre=nombre, estado=estado, theme_key=theme_key)
        self.rows[created.id] = created
        self.next_id += 1
        return created

    def update(self, category_id: int, values: dict[str, str]) -> Category | None:
        current = self.rows.get(category_id)
        if current is None:
            return None
        if "nombre" in values and self.name_taken(values["nombre"], category_id):
            raise ConflictError("Ya existe una categoría con ese nombre")
        updated = dataclasses.replace(current, **values)
        self.rows[category_id] = updated
        return updated


@dataclass
class FakeEvents:
    rows: dict[int, Event] = field(default_factory=dict)
    categories: FakeCategories = field(default_factory=FakeCategories)
    next_id: int = 1

    def list_page(self, page: PageRequest, filters: EventFilters) -> Page[Event]:
        matches = [e for e in self.rows.values() if _matches(e, filters)]
        return _slice(sorted(matches, key=lambda e: e.id), page)

    def find(self, event_id: int) -> Event | None:
        return self.rows.get(event_id)

    def active_category_exists(self, categoria_id: int) -> bool:
        category = self.categories.find(categoria_id)
        return category is not None and category.estado == "ACTIVO"

    def insert(self, values: dict) -> Event:
        created = Event(id=self.next_id, **values)
        self.rows[created.id] = created
        self.next_id += 1
        return created

    def update(self, event_id: int, values: dict) -> Event | None:
        current = self.rows.get(event_id)
        if current is None:
            return None
        updated = dataclasses.replace(current, **values)
        self.rows[event_id] = updated
        return updated


def _matches(event: Event, filters: EventFilters) -> bool:
    if filters.categoria_id is not None and event.categoria_id != filters.categoria_id:
        return False
    if filters.search is not None and filters.search.lower() not in event.nombre.lower():
        return False
    return True


@dataclass
class FakeTicketTypes:
    rows: dict[int, TicketType] = field(default_factory=dict)
    events: FakeEvents = field(default_factory=FakeEvents)
    referenced_ids: set[int] = field(default_factory=set)
    next_id: int = 1

    def list_page(self, page: PageRequest, evento_id: int | None) -> Page[TicketType]:
        matches = [t for t in self.rows.values() if evento_id is None or t.evento_id == evento_id]
        return _slice(sorted(matches, key=lambda t: t.id), page)

    def find(self, ticket_id: int) -> TicketType | None:
        return self.rows.get(ticket_id)

    def event_exists(self, evento_id: int) -> bool:
        return self.events.find(evento_id) is not None

    def event_is_active(self, evento_id: int) -> bool:
        event = self.events.find(evento_id)
        return event is not None and event.estado == "ACTIVO"

    def type_taken(self, evento_id: int, tipo: str, excluding_id: int | None) -> bool:
        return any(
            t.evento_id == evento_id and t.tipo == tipo and t.id != excluding_id
            for t in self.rows.values()
        )

    def insert(self, values: dict) -> TicketType:
        if self.type_taken(values["evento_id"], values["tipo"], None):
            raise ConflictError("Ya existe ese tipo de entrada para el evento")
        created = TicketType(id=self.next_id, **values)
        self.rows[created.id] = created
        self.next_id += 1
        return created

    def update(self, ticket_id: int, values: dict) -> TicketType | None:
        current = self.rows.get(ticket_id)
        if current is None:
            return None
        if "tipo" in values and self.type_taken(current.evento_id, values["tipo"], ticket_id):
            raise ConflictError("Ya existe ese tipo de entrada para el evento")
        updated = dataclasses.replace(current, **values)
        self.rows[ticket_id] = updated
        return updated

    def delete(self, ticket_id: int) -> bool:
        if ticket_id not in self.rows:
            return False
        if ticket_id in self.referenced_ids:
            raise ConflictError("El tipo de entrada tiene compras asociadas")
        del self.rows[ticket_id]
        return True


@dataclass
class FakeStockStore:
    stock: dict[int, int] = field(default_factory=dict)
    operations: dict[int, StoredOperation] = field(default_factory=dict)
    next_operation_id: int = 1


class FakeStockTransaction:
    def __init__(self, store: FakeStockStore) -> None:
        self._store = store

    def insert_operation(self, compra_id: int, tipo: str, payload: dict) -> int | None:
        if any(
            o.compra_id == compra_id and o.tipo == tipo for o in self._store.operations.values()
        ):
            return None
        operation_id = self._store.next_operation_id
        self._store.operations[operation_id] = StoredOperation(
            id=operation_id, compra_id=compra_id, tipo=tipo, payload=payload, resultado=None
        )
        self._store.next_operation_id += 1
        return operation_id

    def find_operation(self, compra_id: int, tipo: str) -> StoredOperation | None:
        for operation in self._store.operations.values():
            if operation.compra_id == compra_id and operation.tipo == tipo:
                return operation
        return None

    def lock_tickets(self, ids: Sequence[int]) -> set[int]:
        return {ticket_id for ticket_id in sorted(ids) if ticket_id in self._store.stock}

    def adjust_stock(self, ticket_id: int, delta: int) -> int | None:
        if ticket_id not in self._store.stock:
            return None
        new_value = self._store.stock[ticket_id] + delta
        if new_value < 0:
            return None
        self._store.stock[ticket_id] = new_value
        return new_value

    def save_result(self, operation_id: int, resultado: dict) -> None:
        current = self._store.operations[operation_id]
        self._store.operations[operation_id] = dataclasses.replace(current, resultado=resultado)


class FakeStockUnitOfWork:
    def __init__(self, store: FakeStockStore) -> None:
        self.store = store

    @contextmanager
    def transaction(self) -> Iterator[FakeStockTransaction]:
        saved_stock = dict(self.store.stock)
        saved_operations = dict(self.store.operations)
        saved_next = self.store.next_operation_id
        try:
            yield FakeStockTransaction(self.store)
        except BaseException:
            self.store.stock = saved_stock
            self.store.operations = saved_operations
            self.store.next_operation_id = saved_next
            raise


@dataclass
class FakeWorld:
    """Estado completo en memoria para una prueba; cada prueba crea el suyo."""

    categories: FakeCategories = field(default_factory=FakeCategories)
    stock_store: FakeStockStore = field(default_factory=FakeStockStore)

    def __post_init__(self) -> None:
        self.events = FakeEvents(categories=self.categories)
        self.ticket_types = FakeTicketTypes(events=self.events)

    def repositories(self) -> Repositories:
        return Repositories(
            categories=self.categories,
            events=self.events,
            ticket_types=self.ticket_types,
            stock=FakeStockUnitOfWork(self.stock_store),
        )
