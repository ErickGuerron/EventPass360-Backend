"""Transporte y traducción de errores para las llamadas internas (token de servicio) de Compras."""

from __future__ import annotations

from typing import Any

import httpx
from eventpass_common.errors import (
    ConflictError,
    DependencyUnavailableError,
    NotFoundError,
    UpstreamInvalidError,
)
from eventpass_common.http_client import HttpTransport, TransportResponse
from eventpass_common.internal_auth import SERVICE_TOKEN_HEADER

INSUFFICIENT_STOCK_CODE = "INSUFFICIENT_STOCK"


def internal_transport(base_url: str, token: str | None, http: httpx.Client) -> HttpTransport:
    """Sin token configurado la llamada no se intenta: fallo controlado, nunca sin autenticar."""
    if not token:
        raise DependencyUnavailableError("INTERNAL_SERVICE_TOKEN no configurado")
    return HttpTransport(base_url, default_headers={SERVICE_TOKEN_HEADER: token}, client=http)


def raise_for_upstream(response: TransportResponse) -> None:
    """Traduce un estado no exitoso de un servicio upstream a un error de la API de Compras."""
    status = response.status_code
    if status == 409:
        code = _error_code(response.payload)
        if code == INSUFFICIENT_STOCK_CODE:
            raise ConflictError("Stock insuficiente", code=INSUFFICIENT_STOCK_CODE)
        raise ConflictError("Conflicto en el servicio upstream", code=code or "CONFLICT")
    if status == 404:
        raise NotFoundError()
    if status >= 500:
        raise DependencyUnavailableError()
    raise UpstreamInvalidError()


def _error_code(payload: Any) -> str | None:
    if isinstance(payload, dict) and isinstance(payload.get("code"), str):
        return payload["code"]
    return None
