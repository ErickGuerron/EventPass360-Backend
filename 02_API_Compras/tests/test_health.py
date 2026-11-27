"""Pruebas de arranque: liveness, readiness controlada, correlación y errores uniformes."""

from eventpass_common.config import load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app
from src.settings import UpstreamSettings


def build_client():
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env={})
    return create_app(settings).test_client()


def test_live_reports_process_alive():
    response = build_client().get("/health/live")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "service": SERVICE_NAME}


def test_ready_has_no_database_dependency_in_p0():
    # Compras P0 no persiste nada: no declara chequeos de BD, así que ready = proceso listo.
    response = build_client().get("/health/ready")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ready", "service": SERVICE_NAME, "checks": {}}


def test_valid_request_id_is_echoed():
    response = build_client().get("/health/live", headers={"X-Request-ID": "abc-123"})

    assert response.headers["X-Request-ID"] == "abc-123"


def test_invalid_request_id_is_replaced_to_prevent_log_injection():
    response = build_client().get("/health/live", headers={"X-Request-ID": "bad id <x>"})

    assert response.headers["X-Request-ID"] != "bad id <x>"
    assert len(response.headers["X-Request-ID"]) == 32


def test_health_preserved_after_composing_cotizacion_route():
    # PRESERVE: el registro del caso de cotización no altera liveness ni la ruta ya existente.
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env={})
    client = create_app(settings, upstreams=UpstreamSettings("http://a", "http://b", None))

    live = client.test_client().get("/health/live")
    unauthenticated = client.test_client().post("/api/compras/cotizar", json={})

    assert live.get_json() == {"status": "ok", "service": SERVICE_NAME}
    assert unauthenticated.status_code == 401


def test_unknown_route_returns_uniform_error_body():
    response = build_client().get("/no-existe")

    assert response.status_code == 404
    body = response.get_json()
    assert body["code"] == "NOT_FOUND"
    assert set(body) == {"code", "message", "request_id"}
