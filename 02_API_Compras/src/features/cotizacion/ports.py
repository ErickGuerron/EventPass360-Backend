"""Puertos de la cotización: lo que el caso de uso necesita de Eventos y Promociones.

Los adaptadores HTTP en ``src/infrastructure/clients`` implementan estos contratos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Credenciales del llamante y correlación para reenviar a los servicios consultados."""

    bearer_token: str = field(repr=False)
    request_id: str | None


@dataclass(frozen=True, slots=True)
class TicketType:
    tipo_entrada_id: int
    precio: Decimal
    stock: int


class TicketCatalog(Protocol):
    """Precio y disponibilidad del tipo de entrada. Lanza NotFoundError si no existe."""

    def get_ticket_type(self, tipo_entrada_id: int, context: RequestContext) -> TicketType: ...


class DiscountProvider(Protocol):
    """Porcentaje de descuento aplicable a la cantidad total de entradas del carrito."""

    def percent_for(self, total_quantity: int, context: RequestContext) -> Decimal: ...
