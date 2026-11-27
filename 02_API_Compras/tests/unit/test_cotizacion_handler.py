"""Caso de uso de cotización con dobles de Eventos y Promociones (sin red)."""

from decimal import Decimal

import pytest
from eventpass_common.errors import ConflictError, NotFoundError
from src.features.cotizacion.domain import RequestedItem
from src.features.cotizacion.handler import CotizarHandler
from tests.support import TEST_CONTEXT, FakeDiscounts, FakeTickets, ticket


def test_repeated_lines_are_grouped_before_the_stock_check():
    # Cada línea (2 y 3) cabe en stock 4; agrupadas suman 5 y deben rechazarse (RN-07).
    tickets = FakeTickets({1: ticket(1, "25.00", 4)})
    discounts = FakeDiscounts()
    items = [RequestedItem(1, 2), RequestedItem(1, 3)]

    with pytest.raises(ConflictError) as raised:
        CotizarHandler(tickets, discounts).cotizar(items, TEST_CONTEXT)

    assert raised.value.code == "INSUFFICIENT_STOCK"
    assert tickets.requested_ids == [1]
    assert discounts.requested_totals == []


def test_insufficient_stock_is_conflict_without_asking_for_a_discount():
    tickets = FakeTickets({1: ticket(1, "25.00", 2)})
    discounts = FakeDiscounts()

    with pytest.raises(ConflictError) as raised:
        CotizarHandler(tickets, discounts).cotizar([RequestedItem(1, 3)], TEST_CONTEXT)

    assert raised.value.code == "INSUFFICIENT_STOCK"
    assert raised.value.status_code == 409
    assert discounts.requested_totals == []


def test_unknown_ticket_type_is_not_found():
    tickets = FakeTickets({})
    discounts = FakeDiscounts()

    with pytest.raises(NotFoundError):
        CotizarHandler(tickets, discounts).cotizar([RequestedItem(9, 1)], TEST_CONTEXT)

    assert discounts.requested_totals == []


@pytest.mark.parametrize(
    ("total", "percent"),
    [(1, "0.00"), (3, "7.00"), (5, "12.00"), (10, "20.00")],
)
def test_discount_tier_comes_from_promotions_for_the_total_ticket_count(total, percent):
    # Porcentajes falsos a propósito: Compras no debe codificar los tramos (RN-03).
    tickets = FakeTickets({1: ticket(1, "25.00", 100), 2: ticket(2, "10.00", 100)})
    discounts = FakeDiscounts({total: percent})
    items = (
        [RequestedItem(1, total - 1), RequestedItem(2, 1)] if total > 1 else [RequestedItem(1, 1)]
    )

    quote = CotizarHandler(tickets, discounts).cotizar(items, TEST_CONTEXT)

    assert discounts.requested_totals == [total]
    assert quote.cantidad_total == total
    assert quote.porcentaje_descuento == Decimal(percent)
    expected_subtotal = (
        Decimal("25.00") * (total - 1) + Decimal("10.00") if total > 1 else Decimal("25.00")
    )
    assert quote.subtotal == expected_subtotal.quantize(Decimal("0.01"))


def test_price_is_taken_from_the_catalog_not_from_the_request_items():
    tickets = FakeTickets({1: ticket(1, "40.00", 10)})
    discounts = FakeDiscounts()

    quote = CotizarHandler(tickets, discounts).cotizar([RequestedItem(1, 2)], TEST_CONTEXT)

    assert quote.lineas[0].precio_unitario == Decimal("40.00")
    assert quote.subtotal == Decimal("80.00")
