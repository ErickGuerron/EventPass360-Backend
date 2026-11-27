"""Endpoint POST /api/compras/cotizar: autorización, validación, errores y respuesta (sin red)."""

import httpx
import pytest
from src.bootstrap import create_app
from src.infrastructure.clients.events_client import EventsClient
from tests.support import FakeDiscounts, FakeTickets, make_settings, make_token, quote_body, ticket

URL = "/api/compras/cotizar"


def _app(key_pair, tickets=None, discounts=None, events=None):
    private_pem, public_pem = key_pair
    return create_app(
        make_settings(public_pem),
        events=events or tickets or FakeTickets({1: ticket(1, "25.00", 100)}),
        promotions=discounts or FakeDiscounts({3: "5.00"}),
    )


def _bearer(key_pair, rol="CLIENTE") -> dict[str, str]:
    private_pem, _ = key_pair
    return {"Authorization": f"Bearer {make_token(private_pem, rol=rol)}"}


def test_reference_case_cp04_returns_exact_quote(key_pair):
    client = _app(key_pair).test_client()

    response = client.post(URL, json=quote_body((1, 3)), headers=_bearer(key_pair))

    assert response.status_code == 200
    body = response.get_json()
    assert body == {
        "subtotal": "75.00",
        "descuento": "3.75",
        "base_imponible": "71.25",
        "iva": "10.69",
        "total": "81.94",
        "porcentaje_descuento": "5.00",
        "cantidad_total": 3,
        "lineas": [
            {
                "tipo_entrada_id": 1,
                "cantidad": 3,
                "precio_unitario": "25.00",
                "importe": "75.00",
            }
        ],
    }


def test_client_supplied_prices_and_totals_are_ignored(key_pair):
    client = _app(key_pair).test_client()
    body = quote_body((1, 3))
    body["items"][0].update({"precio": "0.01", "total": "0.01"})
    body["total"] = "0.01"

    response = client.post(URL, json=body, headers=_bearer(key_pair))

    assert response.get_json()["total"] == "81.94"


def test_missing_token_is_unauthorized(key_pair):
    client = _app(key_pair).test_client()

    response = client.post(URL, json=quote_body((1, 1)))

    assert response.status_code == 401
    assert response.get_json()["code"] == "UNAUTHORIZED"


def test_admin_role_is_forbidden_for_quotes(key_pair):
    tickets = FakeTickets({1: ticket(1, "25.00", 100)})
    discounts = FakeDiscounts()
    client = _app(key_pair, tickets=tickets, discounts=discounts).test_client()

    response = client.post(URL, json=quote_body((1, 1)), headers=_bearer(key_pair, rol="ADMIN"))

    assert response.status_code == 403
    assert response.get_json()["code"] == "FORBIDDEN"
    assert tickets.requested_ids == []


@pytest.mark.parametrize(
    "body",
    [
        quote_body((1, 0)),
        quote_body((1, -1)),
        quote_body((1, 2.5)),
        quote_body((1, "3")),
        {"items": []},
        {"items": [{"tipo_entrada_id": 1, "cantidad": 1}, {"tipo_entrada_id": 1, "cantidad": 0}]},
        None,
    ],
)
def test_invalid_quantities_are_bad_request_without_calling_other_services(key_pair, body):
    tickets = FakeTickets({1: ticket(1, "25.00", 100)})
    discounts = FakeDiscounts()
    client = _app(key_pair, tickets=tickets, discounts=discounts).test_client()

    response = client.post(URL, json=body, headers=_bearer(key_pair))

    assert response.status_code == 400
    assert response.get_json()["code"] == "BAD_REQUEST"
    assert tickets.requested_ids == []
    assert discounts.requested_totals == []


def test_unknown_ticket_type_is_not_found(key_pair):
    client = _app(key_pair, tickets=FakeTickets({})).test_client()

    response = client.post(URL, json=quote_body((99, 1)), headers=_bearer(key_pair))

    assert response.status_code == 404
    assert response.get_json()["code"] == "NOT_FOUND"


def test_insufficient_stock_is_conflict_and_leaves_no_partial_quote(key_pair):
    tickets = FakeTickets({1: ticket(1, "25.00", 2)})
    discounts = FakeDiscounts()
    client = _app(key_pair, tickets=tickets, discounts=discounts).test_client()

    response = client.post(URL, json=quote_body((1, 3)), headers=_bearer(key_pair))

    assert response.status_code == 409
    body = response.get_json()
    assert body["code"] == "INSUFFICIENT_STOCK"
    assert set(body) == {"code", "message", "request_id"}
    assert discounts.requested_totals == []


def test_invalid_events_payload_maps_to_upstream_invalid_502(key_pair):
    events = EventsClient(
        "http://eventos.test",
        httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"id": 1}))),
    )
    client = _app(key_pair, events=events).test_client()

    response = client.post(URL, json=quote_body((1, 1)), headers=_bearer(key_pair))

    assert response.status_code == 502
    assert response.get_json()["code"] == "UPSTREAM_INVALID"


def test_events_timeout_maps_to_gateway_timeout_504(key_pair):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("sin respuesta", request=request)

    events = EventsClient(
        "http://eventos.test", httpx.Client(transport=httpx.MockTransport(handler))
    )
    client = _app(key_pair, events=events).test_client()

    response = client.post(URL, json=quote_body((1, 1)), headers=_bearer(key_pair))

    assert response.status_code == 504
    assert response.get_json()["code"] == "DEPENDENCY_TIMEOUT"


def test_events_unreachable_maps_to_unavailable_503(key_pair):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("conexión rechazada", request=request)

    events = EventsClient(
        "http://eventos.test", httpx.Client(transport=httpx.MockTransport(handler))
    )
    client = _app(key_pair, events=events).test_client()

    response = client.post(URL, json=quote_body((1, 1)), headers=_bearer(key_pair))

    assert response.status_code == 503
    assert response.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"
