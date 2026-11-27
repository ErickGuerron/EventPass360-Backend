"""Adaptador de stock: descuento y reposición en Eventos. Ambas son idempotentes."""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from src.features.confirmar.model import PurchaseLine
from src.features.cotizacion.ports import RequestContext
from src.infrastructure.clients.internal_transport import internal_transport, raise_for_upstream


class StockClient:
    def __init__(self, base_url: str, internal_token: str | None, http: httpx.Client) -> None:
        self._base_url = base_url
        self._token = internal_token
        self._http = http

    def discount(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None:
        self._post("/internal/stock/descontar", compra_id, lines, context)

    def restock(
        self, compra_id: int, lines: Sequence[PurchaseLine], context: RequestContext
    ) -> None:
        self._post("/internal/stock/reponer", compra_id, lines, context)

    def _post(
        self,
        path: str,
        compra_id: int,
        lines: Sequence[PurchaseLine],
        context: RequestContext,
    ) -> None:
        transport = internal_transport(self._base_url, self._token, self._http)
        body = {
            "compra_id": compra_id,
            "items": [
                {"tipo_entrada_id": line.tipo_entrada_id, "cantidad": line.cantidad}
                for line in lines
            ],
        }
        response = transport.request_json(
            "POST",
            path,
            request_id=context.request_id,
            json_body=body,
            retry_safe=True,
        )
        if response.status_code != 200:
            raise_for_upstream(response)
