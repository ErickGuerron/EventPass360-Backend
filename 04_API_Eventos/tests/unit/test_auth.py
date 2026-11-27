"""Autorización: JWT obligatorio, ADMIN para escrituras y token interno cerrado."""

from __future__ import annotations

import pytest
from eventpass_common.config import load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app


def build_client(env: dict[str, str]):
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=env)
    return create_app(settings, env=env).test_client()


def test_read_without_token_is_401(service_env):
    response = build_client(service_env).get("/api/categorias")

    assert response.status_code == 401
    assert response.get_json()["code"] == "UNAUTHORIZED"


def test_read_with_expired_or_forged_token_is_401(service_env, make_token):
    client = build_client(service_env)
    expired = make_token(exp=1)
    response = client.get("/api/categorias", headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


def test_write_by_cliente_is_403_not_allowed(service_env, make_token):
    client = build_client(service_env)
    headers = {"Authorization": f"Bearer {make_token(role='CLIENTE')}"}

    response = client.post("/api/categorias", json={"nombre": "Música"}, headers=headers)

    assert response.status_code == 403
    assert response.get_json()["code"] == "FORBIDDEN"


def test_write_without_verifier_configuration_fails_closed(service_env, make_token):
    env = {"INTERNAL_SERVICE_TOKEN": service_env["INTERNAL_SERVICE_TOKEN"]}
    client = build_client(env)
    headers = {"Authorization": f"Bearer {make_token(role='ADMIN')}"}

    response = client.post("/api/categorias", json={"nombre": "Música"}, headers=headers)

    assert response.status_code == 401


def test_internal_stock_without_service_token_is_401(service_env):
    response = build_client(service_env).post(
        "/internal/stock/descontar",
        json={"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": 1}]},
    )

    assert response.status_code == 401
    assert response.get_json()["code"] == "UNAUTHORIZED"


def test_internal_stock_with_wrong_service_token_is_401(service_env):
    response = build_client(service_env).post(
        "/internal/stock/descontar",
        json={"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": 1}]},
        headers={"X-Service-Token": "otro-token"},
    )

    assert response.status_code == 401


def test_internal_stock_fails_closed_when_token_not_configured(service_env):
    env = {k: v for k, v in service_env.items() if k != "INTERNAL_SERVICE_TOKEN"}
    response = build_client(env).post(
        "/internal/stock/reponer",
        json={"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": 1}]},
        headers={"X-Service-Token": service_env["INTERNAL_SERVICE_TOKEN"]},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("header", ["Basic abc", "Bearer", "token-sin-esquema"])
def test_malformed_authorization_header_is_401(service_env, header):
    response = build_client(service_env).get("/api/eventos", headers={"Authorization": header})

    assert response.status_code == 401
