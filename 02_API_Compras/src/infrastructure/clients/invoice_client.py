"""Adaptador de factura: POST /internal/factura en Facturación con el snapshot de la compra."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import httpx
from eventpass_common.errors import UpstreamInvalidError

from src.features.confirmar.model import Customer, Purchase
from src.features.cotizacion.ports import RequestContext
from src.infrastructure.clients.internal_transport import internal_transport, raise_for_upstream

_CENTS = Decimal("0.01")


class InvoiceClient:
    def __init__(self, base_url: str, internal_token: str | None, http: httpx.Client) -> None:
        self._base_url = base_url
        self._token = internal_token
        self._http = http

    def issue(self, purchase: Purchase, customer: Customer, context: RequestContext) -> int:
        assert purchase.id is not None
        transport = internal_transport(self._base_url, self._token, self._http)
        response = transport.request_json(
            "POST",
            "/internal/factura",
            request_id=context.request_id,
            json_body=_body(purchase, customer),
            retry_safe=True,
        )
        if response.status_code not in (200, 201):
            raise_for_upstream(response)
        return _factura_id(response.payload)


def _body(purchase: Purchase, customer: Customer) -> dict[str, Any]:
    return {
        "compra_id": purchase.id,
        "usuario_id": purchase.usuario_id,
        "cliente": {"nombre": customer.nombre, "correo": customer.correo},
        "evento_lineas": [
            {
                "evento_nombre": line.evento_nombre,
                "tipo_nombre": line.tipo_nombre,
                "cantidad": line.cantidad,
                "precio_unitario": _money(line.precio_unitario),
            }
            for line in purchase.lineas
        ],
        "subtotal": _money(purchase.subtotal),
        "descuento": _money(purchase.descuento),
        "base_imponible": _money(purchase.base_imponible),
        "iva": _money(purchase.iva),
        "total": _money(purchase.total),
    }


def _money(value: Decimal) -> str:
    return format(value.quantize(_CENTS, rounding=ROUND_HALF_UP), "f")


def _factura_id(payload: Any) -> int:
    if not isinstance(payload, dict):
        raise UpstreamInvalidError()
    factura_id = payload.get("factura_id")
    if isinstance(factura_id, bool) or not isinstance(factura_id, int) or factura_id < 1:
        raise UpstreamInvalidError()
    return factura_id
