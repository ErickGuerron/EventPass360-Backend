"""Contrato HTTP de la compra: solicitud idempotente con líneas, y serialización de la respuesta."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from eventpass_common.errors import BadRequestError
from src.features.confirmar.model import Purchase
from src.features.cotizacion.domain import RequestedItem
from src.features.cotizacion.schema import parse_quote_request

_ALLOWED_FIELDS = frozenset({"solicitud_id", "items"})
_CENTS = Decimal("0.01")


def parse_purchase_request(payload: Any) -> tuple[UUID, list[RequestedItem]]:
    """Valida solicitud_id (UUID) e items. Precios y totales del cliente se rechazan o ignoran."""
    if not isinstance(payload, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    unknown = set(payload) - _ALLOWED_FIELDS
    if unknown:
        raise BadRequestError(f"Campos no permitidos: {', '.join(sorted(unknown))}")
    raw_solicitud = payload.get("solicitud_id")
    if not isinstance(raw_solicitud, str):
        raise BadRequestError("solicitud_id debe ser un UUID en texto")
    try:
        solicitud_id = UUID(raw_solicitud)
    except ValueError as exc:
        raise BadRequestError("solicitud_id debe ser un UUID válido") from exc
    items = parse_quote_request({"items": payload.get("items")})
    return solicitud_id, items


def purchase_response(purchase: Purchase) -> dict[str, Any]:
    return {
        "compra_id": purchase.id,
        "usuario_id": purchase.usuario_id,
        "solicitud_id": str(purchase.solicitud_id),
        "estado": purchase.estado,
        "fecha": purchase.fecha.isoformat(timespec="seconds") if purchase.fecha else None,
        "subtotal": _money(purchase.subtotal),
        "descuento": _money(purchase.descuento),
        "base_imponible": _money(purchase.base_imponible),
        "iva": _money(purchase.iva),
        "total": _money(purchase.total),
        "factura_id": purchase.factura_id,
        "motivo_error": purchase.motivo_error,
        "lineas": [
            {
                "tipo_entrada_id": line.tipo_entrada_id,
                "evento_nombre": line.evento_nombre,
                "tipo_nombre": line.tipo_nombre,
                "cantidad": line.cantidad,
                "precio_unitario": _money(line.precio_unitario),
                "importe": _money(line.importe),
            }
            for line in purchase.lineas
        ],
    }


def _money(value: Decimal) -> str:
    return format(value.quantize(_CENTS), "f")
