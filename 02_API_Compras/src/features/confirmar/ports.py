"""Puertos de la confirmación: dependencias del caso de uso (base propia y servicios externos).

Los adaptadores viven en ``src/infrastructure``. El caso de uso no conoce HTTP ni SQL.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from src.features.confirmar.model import Customer, Purchase, PurchaseLine
from src.features.cotizacion.ports import RequestContext


class DuplicateRequestError(Exception):
    """La pareja (usuario, solicitud_id) ya existe en la base propia."""


@dataclass(frozen=True, slots=True)
class TicketDetails:
    tipo_entrada_id: int
    evento_nombre: str
    tipo_nombre: str


class EventDirectory(Protocol):
    """Nombres de evento y de tipo de entrada para copiarlos al snapshot de la compra."""

    def describe_ticket(self, tipo_entrada_id: int, context: RequestContext) -> TicketDetails: ...


class CustomerDirectory(Protocol):
    """Nombre y correo del cliente para la factura, resueltos por Usuarios."""

    def get_customer(self, usuario_id: int, context: RequestContext) -> Customer: ...


class PurchaseRepository(Protocol):
    def find_by_request(self, usuario_id: int, solicitud_id: UUID) -> Purchase | None: ...

    def create_pending(self, purchase: Purchase) -> Purchase:
        """Guarda la compra en PENDIENTE con sus líneas. Lanza DuplicateRequestError si existe."""

    def set_state(
        self, purchase_id: int, estado: str, *, motivo_error: str | None = None
    ) -> None: ...

    def get(self, purchase_id: int) -> Purchase | None: ...

    def list_for_user(self, usuario_id: int) -> list[Purchase]: ...

    def list_all(self) -> list[Purchase]: ...


class StockPort(Protocol):
    """Descuento y reposición en Eventos. Ambas operaciones son idempotentes por compra."""

    def discount(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None: ...

    def restock(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None: ...


class InvoicePort(Protocol):
    """Emisión de la factura en Facturación. Devuelve el id de la factura emitida."""

    def issue(self, purchase: Purchase, customer: Customer, context: RequestContext) -> int: ...
