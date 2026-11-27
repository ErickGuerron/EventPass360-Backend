"""Adaptador de nombres: tipo de entrada y evento en Eventos, con el token del cliente."""

from __future__ import annotations

from typing import Any

import httpx
from eventpass_common.errors import UpstreamInvalidError
from eventpass_common.http_client import HttpTransport

from src.features.confirmar.ports import TicketDetails
from src.features.cotizacion.ports import RequestContext
from src.infrastructure.clients.internal_transport import raise_for_upstream


class EventDirectoryClient:
    """Eventos aplica su autorización de lectura con el Authorization reenviado del cliente."""

    def __init__(self, base_url: str, http: httpx.Client) -> None:
        self._base_url = base_url
        self._http = http

    def describe_ticket(self, tipo_entrada_id: int, context: RequestContext) -> TicketDetails:
        transport = self._transport(context)
        ticket = transport.request_json(
            "GET", f"/api/tipos-entrada/{tipo_entrada_id}", request_id=context.request_id
        )
        if ticket.status_code != 200:
            raise_for_upstream(ticket)
        evento_id, tipo_nombre = _ticket_fields(ticket.payload)

        event = transport.request_json(
            "GET", f"/api/eventos/{evento_id}", request_id=context.request_id
        )
        if event.status_code != 200:
            raise_for_upstream(event)
        return TicketDetails(
            tipo_entrada_id=tipo_entrada_id,
            evento_nombre=_event_name(event.payload),
            tipo_nombre=tipo_nombre,
        )

    def _transport(self, context: RequestContext) -> HttpTransport:
        return HttpTransport(
            self._base_url,
            default_headers={"Authorization": f"Bearer {context.bearer_token}"},
            client=self._http,
        )


def _ticket_fields(payload: Any) -> tuple[int, str]:
    if not isinstance(payload, dict):
        raise UpstreamInvalidError()
    evento_id = payload.get("evento_id")
    tipo = payload.get("tipo")
    if isinstance(evento_id, bool) or not isinstance(evento_id, int) or not isinstance(tipo, str):
        raise UpstreamInvalidError()
    return evento_id, tipo


def _event_name(payload: Any) -> str:
    if not isinstance(payload, dict) or not isinstance(payload.get("nombre"), str):
        raise UpstreamInvalidError()
    return payload["nombre"]
