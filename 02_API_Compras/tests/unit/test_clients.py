"""Adaptadores HTTP de Eventos y Promociones con httpx.MockTransport (sin red)."""

from decimal import Decimal

import httpx
import pytest
from eventpass_common.errors import (
    DependencyTimeoutError,
    DependencyUnavailableError,
    NotFoundError,
    UpstreamInvalidError,
)
from src.features.cotizacion.ports import RequestContext
from src.infrastructure.clients.events_client import EventsClient
from src.infrastructure.clients.promotions_client import PromotionsClient

EVENTS_URL = "http://eventos.test"
PROMOTIONS_URL = "http://promociones.test"
CONTEXT = RequestContext(bearer_token="jwt-del-cliente", request_id="req-1")


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _events(handler) -> EventsClient:
    return EventsClient(EVENTS_URL, _client(handler))


def _promotions(handler, token: str | None = "secreto-interno") -> PromotionsClient:
    return PromotionsClient(PROMOTIONS_URL, token, _client(handler))


def test_events_client_forwards_user_token_and_request_id_and_parses_price_and_stock():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["authorization"] = request.headers["Authorization"]
        seen["request_id"] = request.headers["X-Request-ID"]
        return httpx.Response(200, json={"id": 1, "precio": "25.00", "stock": 97})

    ticket = _events(handler).get_ticket_type(1, CONTEXT)

    assert seen == {
        "path": "/api/tipos-entrada/1",
        "authorization": "Bearer jwt-del-cliente",
        "request_id": "req-1",
    }
    assert ticket.precio == Decimal("25.00")
    assert ticket.stock == 97


def test_events_client_maps_404_to_not_found():
    client = _events(lambda request: httpx.Response(404, json={"code": "NOT_FOUND"}))

    with pytest.raises(NotFoundError):
        client.get_ticket_type(9, CONTEXT)


@pytest.mark.parametrize(
    "payload",
    [
        {"id": 1, "stock": 5},
        {"id": 1, "precio": "25.00"},
        {"id": 1, "precio": 25.0, "stock": 5},
        {"id": 1, "precio": "NaN", "stock": 5},
        {"id": 1, "precio": "-1.00", "stock": 5},
        {"id": 1, "precio": "25.00", "stock": -1},
        {"id": 1, "precio": "25.00", "stock": "5"},
        ["no", "objeto"],
    ],
)
def test_events_client_rejects_incomplete_or_invalid_payload_as_upstream_invalid(payload):
    client = _events(lambda request: httpx.Response(200, json=payload))

    with pytest.raises(UpstreamInvalidError):
        client.get_ticket_type(1, CONTEXT)


def test_events_client_rejects_non_json_body_as_upstream_invalid():
    client = _events(lambda request: httpx.Response(200, text="<html>no json</html>"))

    with pytest.raises(UpstreamInvalidError):
        client.get_ticket_type(1, CONTEXT)


def test_events_client_maps_unreachable_upstream_to_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("conexión rechazada", request=request)

    with pytest.raises(DependencyUnavailableError):
        _events(handler).get_ticket_type(1, CONTEXT)


def test_events_client_maps_read_timeout_to_gateway_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("sin respuesta", request=request)

    with pytest.raises(DependencyTimeoutError):
        _events(handler).get_ticket_type(1, CONTEXT)


def test_promotions_client_sends_internal_token_and_total_quantity_and_parses_percent():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["token"] = request.headers["X-Service-Token"]
        seen["authorization"] = request.headers.get("Authorization")
        seen["body"] = request.read().decode()
        return httpx.Response(200, json={"porcentaje": "5.00"})

    percent = _promotions(handler).percent_for(3, CONTEXT)

    assert seen["path"] == "/internal/promociones/calcular"
    assert seen["token"] == "secreto-interno"
    assert seen["authorization"] is None
    assert '"cantidad_total": 3' in seen["body"] or '"cantidad_total":3' in seen["body"]
    assert percent == Decimal("5.00")


@pytest.mark.parametrize(
    "payload",
    [{}, {"porcentaje": 5}, {"porcentaje": "105.00"}, {"porcentaje": "-1.00"}, {"porcentaje": "x"}],
)
def test_promotions_client_rejects_invalid_percent_as_upstream_invalid(payload):
    client = _promotions(lambda request: httpx.Response(200, json=payload))

    with pytest.raises(UpstreamInvalidError):
        client.percent_for(3, CONTEXT)
