"""Integración HTTP real: la app de Compras llama a Eventos y Promociones por red local."""

import pytest
from src.bootstrap import create_app
from src.settings import UpstreamSettings
from tests.integration.fake_upstreams import SERVICE_TOKEN, RunningUpstream, UpstreamScript
from tests.support import make_settings, make_token, quote_body

pytestmark = pytest.mark.integration

URL = "/api/compras/cotizar"


def _script() -> UpstreamScript:
    return UpstreamScript(
        tickets={1: {"id": 1, "precio": "25.00", "stock": 100}},
        percent_by_total={3: "5.00"},
    )


def _app(key_pair, events_url: str, promotions_url: str):
    _, public_pem = key_pair
    return create_app(
        make_settings(public_pem),
        upstreams=UpstreamSettings(
            events_url=events_url,
            promotions_url=promotions_url,
            internal_service_token=SERVICE_TOKEN,
        ),
    )


def test_cp04_quote_end_to_end_over_real_http(key_pair):
    private_pem, _ = key_pair
    script = _script()
    with RunningUpstream(script) as upstream:
        client = _app(key_pair, upstream.url, upstream.url).test_client()
        token = make_token(private_pem)

        response = client.post(
            URL,
            json=quote_body((1, 3)),
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    body = response.get_json()
    assert (body["subtotal"], body["descuento"], body["base_imponible"]) == (
        "75.00",
        "3.75",
        "71.25",
    )
    assert (body["iva"], body["total"]) == ("10.69", "81.94")
    assert {"path": "/api/tipos-entrada/1", "authorization": f"Bearer {token}"} in script.received
    assert {
        "path": "/internal/promociones/calcular",
        "service_token": SERVICE_TOKEN,
    } in script.received


def test_events_answering_unavailable_returns_503(key_pair):
    # Un puerto cerrado en este host agota el tiempo (ConnectTimeout -> 504) en lugar de rechazar;
    # el rechazo (ConnectError -> 503) se verifica en tests/unit/test_cotizacion_route.py.
    script = _script()
    script.events_status_override = 503
    private_pem, _ = key_pair
    with RunningUpstream(script) as upstream:
        client = _app(key_pair, upstream.url, upstream.url).test_client()

        response = client.post(
            URL,
            json=quote_body((1, 1)),
            headers={"Authorization": f"Bearer {make_token(private_pem)}"},
        )

    assert response.status_code == 503
    assert response.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"


def test_invalid_events_json_returns_upstream_invalid_502(key_pair):
    script = _script()
    script.events_body_override = "<html>sin JSON</html>"
    private_pem, _ = key_pair
    with RunningUpstream(script) as upstream:
        client = _app(key_pair, upstream.url, upstream.url).test_client()

        response = client.post(
            URL,
            json=quote_body((1, 1)),
            headers={"Authorization": f"Bearer {make_token(private_pem)}"},
        )

    assert response.status_code == 502
    assert response.get_json()["code"] == "UPSTREAM_INVALID"


def test_missing_user_token_never_reaches_upstream_services(key_pair):
    script = _script()
    with RunningUpstream(script) as upstream:
        client = _app(key_pair, upstream.url, upstream.url).test_client()

        response = client.post(URL, json=quote_body((1, 1)))

    assert response.status_code == 401
    assert script.received == []
