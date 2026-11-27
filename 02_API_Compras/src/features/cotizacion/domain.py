"""Cálculo de cotización en dominio puro: sin Flask, sin HTTP y sin estado.

Reglas: RN-01 (descuento por cantidad total), RN-04 (IVA 15 % tras el descuento),
RN-05 (Decimal con ROUND_HALF_UP a dos decimales) y RN-07 (agrupar antes de validar stock).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

IVA_RATE = Decimal("0.15")
_CENT = Decimal("0.01")
_HUNDRED = Decimal("100")


@dataclass(frozen=True, slots=True)
class RequestedItem:
    """Línea solicitada por el cliente. Solo identifica tipo y cantidad, nunca precio."""

    tipo_entrada_id: int
    cantidad: int


@dataclass(frozen=True, slots=True)
class PricedLine:
    """Línea con el precio unitario que devuelve Eventos."""

    tipo_entrada_id: int
    cantidad: int
    precio_unitario: Decimal


@dataclass(frozen=True, slots=True)
class QuoteLine:
    tipo_entrada_id: int
    cantidad: int
    precio_unitario: Decimal
    importe: Decimal


@dataclass(frozen=True, slots=True)
class Quote:
    subtotal: Decimal
    descuento: Decimal
    base_imponible: Decimal
    iva: Decimal
    total: Decimal
    porcentaje_descuento: Decimal
    cantidad_total: int
    lineas: tuple[QuoteLine, ...]


def round_money(value: Decimal) -> Decimal:
    """Redondea a dos decimales, mitad hacia arriba (RN-05)."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def group_requested_items(items: Iterable[RequestedItem]) -> list[RequestedItem]:
    """Suma cantidades de líneas con el mismo tipo, conservando el orden de primera aparición."""
    totals: dict[int, int] = {}
    for item in items:
        totals[item.tipo_entrada_id] = totals.get(item.tipo_entrada_id, 0) + item.cantidad
    return [RequestedItem(tipo_entrada_id=tipo, cantidad=qty) for tipo, qty in totals.items()]


def total_quantity(items: Iterable[RequestedItem]) -> int:
    return sum(item.cantidad for item in items)


def calculate_quote(lines: Sequence[PricedLine], porcentaje: Decimal) -> Quote:
    """Secuencia oficial subtotal, descuento, base, IVA y total, con redondeo por etapa."""
    quote_lines = tuple(
        QuoteLine(
            tipo_entrada_id=line.tipo_entrada_id,
            cantidad=line.cantidad,
            precio_unitario=round_money(line.precio_unitario),
            importe=round_money(line.precio_unitario * line.cantidad),
        )
        for line in lines
    )
    subtotal = round_money(
        sum((line.precio_unitario * line.cantidad for line in lines), Decimal(0))
    )
    descuento = round_money(subtotal * porcentaje / _HUNDRED)
    base = subtotal - descuento
    iva = round_money(base * IVA_RATE)
    return Quote(
        subtotal=subtotal,
        descuento=descuento,
        base_imponible=base,
        iva=iva,
        total=base + iva,
        porcentaje_descuento=round_money(porcentaje),
        cantidad_total=sum(line.cantidad for line in lines),
        lineas=quote_lines,
    )
