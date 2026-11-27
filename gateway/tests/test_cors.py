"""CORS del gateway con un transporte simulado: solo orígenes explícitos, sin red."""

import httpx
import pytest
from eventpass_common.config import ConfigurationError, load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app
from src.cors import load_allowed_origins

UPSTREAMS = {
    "compras": "http://compras.test",
    "usuarios": "http://usuarios.test",
    "eventos": "http://eventos.test",
    "promociones": "http://promociones.test",
    "facturacion": "http://facturacion.test",
}
FRONT = "http://localhost:8081"
OTHER = "https://evil.example"


def build_client():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": []})

    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env={})
    app = create_app(
        settings,
        UPSTREAMS,
        transport=httpx.MockTransport(handler),
        allowed_origins=frozenset({FRONT, "http://127.0.0.1:8081"}),
    )
    return app.test_client()


def test_preflight_from_the_flutter_front_is_answered_with_allowed_headers():
    response = build_client().options(
        "/api/eventos",
        headers={
            "Origin": FRONT,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 204
    assert response.headers["Access-Control-Allow-Origin"] == FRONT
    assert "POST" in response.headers["Access-Control-Allow-Methods"]
    assert "Authorization" in response.headers["Access-Control-Allow-Headers"]


def test_real_request_from_allowed_origin_gets_cors_headers_and_exposes_download_headers():
    response = build_client().get("/api/eventos", headers={"Origin": FRONT})

    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == FRONT
    assert "Content-Disposition" in response.headers["Access-Control-Expose-Headers"]
    assert "Origin" in response.headers["Vary"]


def test_foreign_origin_gets_no_allow_origin_header_and_preflight_is_refused():
    client = build_client()

    real = client.get("/api/eventos", headers={"Origin": OTHER})
    preflight = client.options(
        "/api/eventos",
        headers={"Origin": OTHER, "Access-Control-Request-Method": "GET"},
    )

    assert real.status_code == 200
    assert "Access-Control-Allow-Origin" not in real.headers
    assert preflight.status_code == 403
    assert "Access-Control-Allow-Origin" not in preflight.headers


def test_requests_without_origin_are_untouched():
    response = build_client().get("/api/eventos")

    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response.headers


def test_default_origins_cover_the_fixed_front_port_8081():
    origins = load_allowed_origins(env={})

    assert "http://localhost:8081" in origins
    assert "http://127.0.0.1:8081" in origins


def test_configured_origins_are_parsed_and_trailing_slashes_removed():
    origins = load_allowed_origins(
        env={"CORS_ALLOWED_ORIGINS": " https://app.example/ , http://localhost:8081"}
    )

    assert origins == frozenset({"https://app.example", "http://localhost:8081"})


@pytest.mark.parametrize("raw", ["*", "app.example", "http://ok.example, *"])
def test_wildcard_or_non_http_origins_are_rejected(raw):
    with pytest.raises(ConfigurationError):
        load_allowed_origins(env={"CORS_ALLOWED_ORIGINS": raw})
