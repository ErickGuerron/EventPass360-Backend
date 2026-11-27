"""Adaptador HTTP hacia Eventos (GET /api/tipos-entrada/<id>). Compone el transporte común."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from eventpass_common.errors import NotFoundError, UpstreamInvalidError
from eventpass_common.http_client import HttpTransport

from src.features.cotizacion.ports import RequestContext, TicketType


class EventsClient:
    """Reenvía el Authorization del usuario: Eventos aplica su propia autorización de lectura."""

    def __init__(self, base_url: str, http: httpx.Client) -> None:
        self._base_url = base_url
        self._http = http

    def get_ticket_type(self, tipo_entrada_id: int, context: RequestContext) -> TicketType:
        transport = HttpTransport(
            self._base_url,
            default_headers={"Authorization": f"Bearer {context.bearer_token}"},
            client=self._http,
        )
        response = transport.request_json(
            "GET",
            f"/api/tipos-entrada/{tipo_entrada_id}",
            request_id=context.request_id,
        )
        if response.status_code == 404:
            raise NotFoundError()
        if response.status_code != 200:
            raise UpstreamInvalidError()
        return _parse_ticket(tipo_entrada_id, response.payload)


def _parse_ticket(tipo_entrada_id: int, payload: Any) -> TicketType:
    if not isinstance(payload, dict):
        raise UpstreamInvalidError()
    return TicketType(
        tipo_entrada_id=tipo_entrada_id,
        precio=_parse_price(payload.get("precio")),
        stock=_parse_stock(payload.get("stock")),
    )


def _parse_price(raw: Any) -> Decimal:
    if not isinstance(raw, str):
        raise UpstreamInvalidError()
    try:
        price = Decimal(raw)
    except InvalidOperation as exc:
        raise UpstreamInvalidError() from exc
    if not price.is_finite() or price < 0:
        raise UpstreamInvalidError()
    return price


def _parse_stock(raw: Any) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        raise UpstreamInvalidError()
    return raw
