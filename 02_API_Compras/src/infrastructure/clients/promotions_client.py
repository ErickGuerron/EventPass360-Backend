"""Adaptador HTTP hacia Promociones (POST /internal/promociones/calcular), con token interno."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from eventpass_common.errors import UpstreamInvalidError
from eventpass_common.http_client import HttpTransport

from src.features.cotizacion.ports import RequestContext

SERVICE_TOKEN_HEADER = "X-Service-Token"
CALCULATE_PATH = "/internal/promociones/calcular"


class PromotionsClient:
    """Consulta de descuento interna: se envía el token de servicio, nunca el del usuario."""

    def __init__(self, base_url: str, service_token: str | None, http: httpx.Client) -> None:
        self._base_url = base_url
        self._service_token = service_token
        self._http = http

    def percent_for(self, total_quantity: int, context: RequestContext) -> Decimal:
        headers = {SERVICE_TOKEN_HEADER: self._service_token} if self._service_token else {}
        transport = HttpTransport(self._base_url, default_headers=headers, client=self._http)
        response = transport.request_json(
            "POST",
            CALCULATE_PATH,
            request_id=context.request_id,
            json_body={"cantidad_total": total_quantity},
        )
        if response.status_code != 200:
            raise UpstreamInvalidError()
        return _parse_percent(response.payload)


def _parse_percent(payload: Any) -> Decimal:
    raw = payload.get("porcentaje") if isinstance(payload, dict) else None
    if not isinstance(raw, str):
        raise UpstreamInvalidError()
    try:
        percent = Decimal(raw)
    except InvalidOperation as exc:
        raise UpstreamInvalidError() from exc
    if not percent.is_finite() or not Decimal(0) <= percent <= Decimal(100):
        raise UpstreamInvalidError()
    return percent
