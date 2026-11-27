"""Entrada y salida JSON de la cotización. Valida forma y tipos; nunca consulta otros servicios."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from eventpass_common.errors import BadRequestError
from src.features.cotizacion.domain import Quote, QuoteLine, RequestedItem


def parse_quote_request(payload: Any) -> list[RequestedItem]:
    """Valida items con tipo_entrada_id y cantidad enteros positivos; ignora precios del cliente."""
    if not isinstance(payload, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    raw_items = payload.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise BadRequestError("items debe ser una lista no vacía")
    return [_parse_item(raw) for raw in raw_items]


def quote_response(quote: Quote) -> dict[str, Any]:
    """Serializa la cotización con importes como cadenas decimales de dos cifras (RN-05)."""
    return {
        "subtotal": _money(quote.subtotal),
        "descuento": _money(quote.descuento),
        "base_imponible": _money(quote.base_imponible),
        "iva": _money(quote.iva),
        "total": _money(quote.total),
        "porcentaje_descuento": _money(quote.porcentaje_descuento),
        "cantidad_total": quote.cantidad_total,
        "lineas": [_line_response(line) for line in quote.lineas],
    }


def _parse_item(raw: Any) -> RequestedItem:
    if not isinstance(raw, dict):
        raise BadRequestError("Cada línea debe ser un objeto con tipo_entrada_id y cantidad")
    return RequestedItem(
        tipo_entrada_id=_positive_int(raw.get("tipo_entrada_id"), "tipo_entrada_id"),
        cantidad=_positive_int(raw.get("cantidad"), "cantidad"),
    )


def _positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise BadRequestError(f"{field_name} debe ser un entero positivo")
    return value


def _line_response(line: QuoteLine) -> dict[str, Any]:
    return {
        "tipo_entrada_id": line.tipo_entrada_id,
        "cantidad": line.cantidad,
        "precio_unitario": _money(line.precio_unitario),
        "importe": _money(line.importe),
    }


def _money(value: Decimal) -> str:
    return format(value, "f")
