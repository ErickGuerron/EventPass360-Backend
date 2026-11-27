"""Proxy HTTP explícito: reenvía solo cabeceras permitidas y traduce fallos de upstream."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import httpx
from eventpass_common.errors import (
    DependencyTimeoutError,
    DependencyUnavailableError,
    UpstreamInvalidError,
)

FORWARDED_REQUEST_HEADERS = ("authorization", "content-type", "accept", "accept-language")
RETURNED_RESPONSE_HEADERS = ("content-type", "content-disposition", "cache-control", "x-request-id")


@dataclass(frozen=True, slots=True)
class ProxyResult:
    status_code: int
    body: bytes
    headers: dict[str, str]


class UpstreamProxy:
    """Mapea nombres lógicos de servicio a URLs configuradas por el operador."""

    def __init__(self, base_urls: Mapping[str, str], client: httpx.Client) -> None:
        self._base_urls = dict(base_urls)
        self._client = client

    def forward(
        self,
        *,
        upstream: str,
        method: str,
        path: str,
        query: Sequence[tuple[str, str]],
        body: bytes,
        incoming_headers: Mapping[str, str],
        request_id: str,
    ) -> ProxyResult:
        """Reenvía la petición. ``incoming_headers`` debe tener las claves en minúsculas."""
        base_url = self._base_urls.get(upstream)
        if base_url is None:
            raise DependencyUnavailableError()
        headers = {
            name: incoming_headers[name]
            for name in FORWARDED_REQUEST_HEADERS
            if name in incoming_headers
        }
        headers["X-Request-ID"] = request_id
        try:
            response = self._client.request(
                method, f"{base_url}{path}", params=list(query), content=body, headers=headers
            )
        except httpx.TimeoutException as exc:
            raise DependencyTimeoutError() from exc
        except httpx.ProtocolError as exc:
            raise UpstreamInvalidError() from exc
        except httpx.TransportError as exc:
            raise DependencyUnavailableError() from exc
        return ProxyResult(
            status_code=response.status_code,
            body=response.content,
            headers={
                name: response.headers[name]
                for name in RETURNED_RESPONSE_HEADERS
                if name in response.headers
            },
        )
