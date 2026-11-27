"""Pruebas del gateway con un transporte simulado: sin red ni servicios reales."""

import httpx
from eventpass_common.config import load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app

UPSTREAMS = {
    "compras": "http://compras.test",
    "usuarios": "http://usuarios.test",
    "eventos": "http://eventos.test",
    "promociones": "http://promociones.test",
    "facturacion": "http://facturacion.test",
}


def build_client(handler):
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env={})
    transport = httpx.MockTransport(handler)
    return create_app(settings, UPSTREAMS, transport=transport).test_client()


def test_pdf_bytes_and_download_headers_are_preserved():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"%PDF-1.4 fake",
            headers={
                "Content-Type": "application/pdf",
                "Content-Disposition": 'attachment; filename="factura-1.pdf"',
            },
        )

    response = build_client(handler).get("/api/factura/1/pdf")

    assert response.status_code == 200
    assert response.data == b"%PDF-1.4 fake"
    assert response.headers["Content-Type"] == "application/pdf"
    assert response.headers["Content-Disposition"] == 'attachment; filename="factura-1.pdf"'


def test_only_allowed_headers_are_forwarded_and_request_id_is_propagated():
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(request.headers)
        return httpx.Response(200, json={"ok": True})

    client = build_client(handler)
    client.get(
        "/api/compras/estadisticas",
        headers={
            "Authorization": "Bearer token-de-prueba",
            "X-Forwarded-For": "10.0.0.9",
            "X-Request-ID": "req-42",
        },
    )

    assert seen["authorization"] == "Bearer token-de-prueba"
    assert seen["x-request-id"] == "req-42"
    assert "x-forwarded-for" not in seen


def test_unreachable_upstream_returns_503_with_uniform_body():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sin conexión", request=request)

    response = build_client(handler).get("/api/eventos")

    assert response.status_code == 503
    assert response.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"


def test_upstream_timeout_returns_504():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("tiempo agotado", request=request)

    response = build_client(handler).get("/api/eventos")

    assert response.status_code == 504
    assert response.get_json()["code"] == "DEPENDENCY_TIMEOUT"


def test_malformed_upstream_response_returns_502():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.RemoteProtocolError("respuesta corrupta", request=request)

    response = build_client(handler).get("/api/eventos")

    assert response.status_code == 502
    assert response.get_json()["code"] == "UPSTREAM_INVALID"


def test_unlisted_and_internal_routes_are_never_forwarded():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={})

    client = build_client(handler)

    assert client.post("/internal/stock/descontar").status_code == 404
    assert client.post("/api/factura", json={}).status_code == 405
    assert calls == []


def test_gateway_is_ready_even_when_upstreams_are_down():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("caído", request=request)

    client = build_client(handler)

    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
