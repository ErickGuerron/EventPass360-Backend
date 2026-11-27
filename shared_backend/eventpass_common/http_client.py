"""Transporte HTTP interno entre servicios: timeouts, correlación y un único reintento seguro."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx

from eventpass_common.errors import (
    DependencyTimeoutError,
    DependencyUnavailableError,
    UpstreamInvalidError,
)

REQUEST_ID_HEADER = "X-Request-ID"
DEFAULT_TIMEOUT = httpx.Timeout(connect=2.0, read=5.0, write=5.0, pool=2.0)


@dataclass(frozen=True, slots=True)
class TransportResponse:
    status_code: int
    payload: Any


class HttpTransport:
    """Cliente genérico sin métodos de negocio: los adaptadores de cada servicio lo componen."""

    def __init__(
        self,
        base_url: str,
        *,
        default_headers: Mapping[str, str] | None = None,
        timeout: httpx.Timeout = DEFAULT_TIMEOUT,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._headers = dict(default_headers or {})
        self._client = client or httpx.Client(timeout=timeout)

    def request_json(
        self,
        method: str,
        path: str,
        *,
        request_id: str | None = None,
        json_body: Any = None,
        params: Mapping[str, str] | None = None,
        retry_safe: bool = False,
    ) -> TransportResponse:
        """Envía una petición JSON. ``retry_safe`` solo se activa en operaciones idempotentes."""
        attempts = 2 if retry_safe else 1
        headers = dict(self._headers)
        if request_id:
            headers[REQUEST_ID_HEADER] = request_id
        for attempt in range(1, attempts + 1):
            try:
                response = self._client.request(
                    method,
                    f"{self._base_url}{path}",
                    json=json_body,
                    params=params,
                    headers=headers,
                )
            except httpx.TimeoutException as exc:
                if attempt == attempts:
                    raise DependencyTimeoutError() from exc
            except httpx.ProtocolError as exc:
                raise UpstreamInvalidError() from exc
            except httpx.TransportError as exc:
                if attempt == attempts:
                    raise DependencyUnavailableError() from exc
            else:
                return _interpret(response)
        raise DependencyUnavailableError()

    def close(self) -> None:
        self._client.close()


def _interpret(response: httpx.Response) -> TransportResponse:
    if response.status_code == 503:
        raise DependencyUnavailableError()
    if response.status_code >= 500:
        raise UpstreamInvalidError()
    try:
        payload = response.json() if response.content else None
    except ValueError as exc:
        raise UpstreamInvalidError() from exc
    return TransportResponse(status_code=response.status_code, payload=payload)
