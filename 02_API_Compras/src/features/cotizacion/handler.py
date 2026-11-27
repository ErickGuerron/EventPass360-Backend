"""Caso de uso POST /api/compras/cotizar: precios y stock de Eventos, descuento de Promociones."""

from __future__ import annotations

from collections.abc import Sequence

from eventpass_common.errors import ConflictError
from src.features.cotizacion.domain import (
    PricedLine,
    Quote,
    RequestedItem,
    calculate_quote,
    group_requested_items,
    total_quantity,
)
from src.features.cotizacion.ports import DiscountProvider, RequestContext, TicketCatalog


class CotizarHandler:
    def __init__(self, tickets: TicketCatalog, discounts: DiscountProvider) -> None:
        self._tickets = tickets
        self._discounts = discounts

    def cotizar(self, items: Sequence[RequestedItem], context: RequestContext) -> Quote:
        grouped = group_requested_items(items)
        priced_lines = [self._price_line(item, context) for item in grouped]
        percent = self._discounts.percent_for(total_quantity(grouped), context)
        return calculate_quote(priced_lines, percent)

    def _price_line(self, item: RequestedItem, context: RequestContext) -> PricedLine:
        ticket = self._tickets.get_ticket_type(item.tipo_entrada_id, context)
        if ticket.stock < item.cantidad:
            raise ConflictError("Stock insuficiente", code="INSUFFICIENT_STOCK")
        return PricedLine(
            tipo_entrada_id=item.tipo_entrada_id,
            cantidad=item.cantidad,
            precio_unitario=ticket.precio,
        )
