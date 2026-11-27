"""Dominio puro de la cotización: cálculo monetario, redondeo y agrupación (sin Flask ni HTTP)."""

from decimal import Decimal

import pytest
from src.features.cotizacion.domain import (
    PricedLine,
    RequestedItem,
    calculate_quote,
    group_requested_items,
    round_money,
    total_quantity,
)


def test_reference_case_cp04_three_tickets_at_25_with_five_percent():
    quote = calculate_quote(
        [PricedLine(tipo_entrada_id=1, cantidad=3, precio_unitario=Decimal("25.00"))],
        Decimal("5.00"),
    )

    assert quote.subtotal == Decimal("75.00")
    assert quote.descuento == Decimal("3.75")
    assert quote.base_imponible == Decimal("71.25")
    assert quote.iva == Decimal("10.69")
    assert quote.total == Decimal("81.94")
    assert quote.cantidad_total == 3


def test_line_importe_is_quantity_times_unit_price():
    quote = calculate_quote(
        [
            PricedLine(tipo_entrada_id=1, cantidad=2, precio_unitario=Decimal("10.00")),
            PricedLine(tipo_entrada_id=2, cantidad=1, precio_unitario=Decimal("7.50")),
        ],
        Decimal("0.00"),
    )

    importes = [(line.tipo_entrada_id, line.importe) for line in quote.lineas]
    assert importes == [(1, Decimal("20.00")), (2, Decimal("7.50"))]
    assert quote.subtotal == Decimal("27.50")
    assert quote.cantidad_total == 3


def test_discount_is_rounded_half_up_not_bankers_rounding():
    # 10.10 x 5 % = 0.505 -> 0.51 con ROUND_HALF_UP (ROUND_HALF_EVEN daría 0.50).
    quote = calculate_quote(
        [PricedLine(tipo_entrada_id=1, cantidad=1, precio_unitario=Decimal("10.10"))],
        Decimal("5.00"),
    )

    assert quote.descuento == Decimal("0.51")


def test_iva_is_rounded_half_up_on_the_taxable_base():
    # 0.30 x 0.15 = 0.045 -> 0.05 con ROUND_HALF_UP.
    quote = calculate_quote(
        [PricedLine(tipo_entrada_id=1, cantidad=1, precio_unitario=Decimal("0.30"))],
        Decimal("0.00"),
    )

    assert quote.iva == Decimal("0.05")
    assert quote.total == Decimal("0.35")


@pytest.mark.parametrize("percent", [Decimal("0.00"), Decimal("0")])
def test_zero_percent_produces_zero_discount(percent):
    quote = calculate_quote(
        [PricedLine(tipo_entrada_id=1, cantidad=2, precio_unitario=Decimal("25.00"))],
        percent,
    )

    assert quote.descuento == Decimal("0.00")
    assert quote.base_imponible == Decimal("50.00")


def test_group_requested_items_merges_repeated_ticket_types_in_first_appearance_order():
    items = [
        RequestedItem(tipo_entrada_id=1, cantidad=2),
        RequestedItem(tipo_entrada_id=2, cantidad=1),
        RequestedItem(tipo_entrada_id=1, cantidad=3),
    ]

    grouped = group_requested_items(items)

    assert grouped == [
        RequestedItem(tipo_entrada_id=1, cantidad=5),
        RequestedItem(tipo_entrada_id=2, cantidad=1),
    ]
    assert total_quantity(grouped) == 6


def test_round_money_uses_two_decimals_half_up():
    assert round_money(Decimal("2.345")) == Decimal("2.35")
    assert round_money(Decimal("2")) == Decimal("2.00")
