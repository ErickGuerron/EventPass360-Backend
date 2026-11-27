"""Dobles de la confirmación: repositorio en memoria y adaptadores que registran llamadas."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timezone
from uuid import UUID

from eventpass_common.errors import DependencyUnavailableError
from src.features.confirmar.model import Customer, Purchase, PurchaseLine
from src.features.confirmar.ports import DuplicateRequestError, TicketDetails
from src.features.cotizacion.ports import RequestContext
from tests.support import TEST_CONTEXT


class FakePurchaseRepository:
    def __init__(self) -> None:
        self._by_id: dict[int, Purchase] = {}
        self._next_id = 1

    def find_by_request(self, usuario_id: int, solicitud_id: UUID) -> Purchase | None:
        for purchase in self._by_id.values():
            if purchase.usuario_id == usuario_id and purchase.solicitud_id == solicitud_id:
                return purchase
        return None

    def create_pending(self, purchase: Purchase) -> Purchase:
        if self.find_by_request(purchase.usuario_id, purchase.solicitud_id) is not None:
            raise DuplicateRequestError()
        saved = replace(
            purchase, id=self._next_id, fecha=datetime(2026, 11, 27, tzinfo=timezone.utc)
        )
        self._by_id[self._next_id] = saved
        self._next_id += 1
        return saved

    def set_state(self, purchase_id: int, estado: str, *, motivo_error: str | None = None) -> None:
        self._by_id[purchase_id] = replace(
            self._by_id[purchase_id], estado=estado, motivo_error=motivo_error
        )

    def get(self, purchase_id: int) -> Purchase | None:
        return self._by_id.get(purchase_id)

    def list_for_user(self, usuario_id: int) -> list[Purchase]:
        return [item for item in self._by_id.values() if item.usuario_id == usuario_id]

    def list_all(self) -> list[Purchase]:
        return list(self._by_id.values())

    def state_of(self, purchase_id: int) -> str:
        return self._by_id[purchase_id].estado

    def motivo_of(self, purchase_id: int) -> str | None:
        return self._by_id[purchase_id].motivo_error


class FakeEventDirectory:
    def describe_ticket(self, tipo_entrada_id: int, context: RequestContext) -> TicketDetails:
        return TicketDetails(
            tipo_entrada_id=tipo_entrada_id,
            evento_nombre=f"Evento {tipo_entrada_id}",
            tipo_nombre=f"Tipo {tipo_entrada_id}",
        )


class FakeCustomers:
    def __init__(self) -> None:
        self.requested_ids: list[int] = []

    def get_customer(self, usuario_id: int, context: RequestContext) -> Customer:
        self.requested_ids.append(usuario_id)
        return Customer(nombre="Ana López", correo="ana@example.com")


class FakeStock:
    """Registra descuentos y reposiciones. ``fail_discount`` puede ser un error a lanzar una vez."""

    def __init__(self) -> None:
        self.discounts: list[tuple[int, tuple[PurchaseLine, ...]]] = []
        self.restocks: list[tuple[int, tuple[PurchaseLine, ...]]] = []
        self.discount_errors: list[Exception] = []
        self.restock_error: Exception | None = None

    def discount(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None:
        if self.discount_errors:
            raise self.discount_errors.pop(0)
        self.discounts.append((compra_id, tuple(lines)))

    def restock(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None:
        if self.restock_error is not None:
            raise self.restock_error
        self.restocks.append((compra_id, tuple(lines)))


class FakeInvoices:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.issued: list[tuple[int, Customer]] = []

    def issue(self, purchase: Purchase, customer: Customer, context: RequestContext) -> int:
        if self.error is not None:
            raise self.error
        assert purchase.id is not None
        self.issued.append((purchase.id, customer))
        return 900 + purchase.id


def unavailable() -> DependencyUnavailableError:
    return DependencyUnavailableError()


CONTEXT = TEST_CONTEXT
