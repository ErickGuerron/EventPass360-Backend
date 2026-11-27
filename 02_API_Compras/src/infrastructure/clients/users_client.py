"""Adaptador de clientes: GET /internal/usuarios/<id> en Usuarios para los datos de la factura."""

from __future__ import annotations

from typing import Any

import httpx
from eventpass_common.errors import UpstreamInvalidError

from src.features.confirmar.model import Customer
from src.features.cotizacion.ports import RequestContext
from src.infrastructure.clients.internal_transport import internal_transport, raise_for_upstream


class UsersClient:
    def __init__(self, base_url: str, internal_token: str | None, http: httpx.Client) -> None:
        self._base_url = base_url
        self._token = internal_token
        self._http = http

    def get_customer(self, usuario_id: int, context: RequestContext) -> Customer:
        transport = internal_transport(self._base_url, self._token, self._http)
        response = transport.request_json(
            "GET",
            f"/internal/usuarios/{usuario_id}",
            request_id=context.request_id,
            retry_safe=True,
        )
        if response.status_code != 200:
            raise_for_upstream(response)
        return _parse_customer(response.payload)


def _parse_customer(payload: Any) -> Customer:
    if not isinstance(payload, dict):
        raise UpstreamInvalidError()
    nombre = payload.get("nombre")
    correo = payload.get("correo")
    if not isinstance(nombre, str) or not isinstance(correo, str):
        raise UpstreamInvalidError()
    return Customer(nombre=nombre, correo=correo)
