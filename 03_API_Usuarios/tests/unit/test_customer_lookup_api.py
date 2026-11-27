"""Endpoint interno GET /internal/usuarios/<id>: token de servicio y datos de contacto."""

import pytest
from eventpass_common.config import load_service_settings
from src.bootstrap import create_app

SERVICE_TOKEN = "token-interno-de-prueba"


@pytest.fixture
def internal_client(fake_repository, token_issuer):
    settings = load_service_settings("usuarios", 5001, env={})
    app = create_app(
        settings,
        user_repository=fake_repository,
        token_issuer=token_issuer,
        internal_service_token=SERVICE_TOKEN,
    )
    fake_repository.insert_user(
        nombre="Ana Pérez",
        correo="ana@example.com",
        password_hash="hash-no-expuesto",
        rol_id=fake_repository.roles["CLIENTE"],
    )
    return app.test_client()


def test_service_with_valid_token_gets_contact_data(internal_client):
    response = internal_client.get(
        "/internal/usuarios/1", headers={"X-Service-Token": SERVICE_TOKEN}
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "usuario_id": 1,
        "nombre": "Ana Pérez",
        "correo": "ana@example.com",
    }


def test_response_never_exposes_password_hash(internal_client):
    response = internal_client.get(
        "/internal/usuarios/1", headers={"X-Service-Token": SERVICE_TOKEN}
    )

    assert "hash-no-expuesto" not in response.get_data(as_text=True)


def test_missing_service_token_is_unauthorized(internal_client):
    assert internal_client.get("/internal/usuarios/1").status_code == 401


def test_wrong_service_token_is_unauthorized(internal_client):
    response = internal_client.get(
        "/internal/usuarios/1", headers={"X-Service-Token": "otro-token"}
    )

    assert response.status_code == 401


def test_unknown_user_is_not_found(internal_client):
    response = internal_client.get(
        "/internal/usuarios/999", headers={"X-Service-Token": SERVICE_TOKEN}
    )

    assert response.status_code == 404


def test_unconfigured_service_token_fails_closed(fake_repository, token_issuer):
    settings = load_service_settings("usuarios", 5001, env={})
    app = create_app(
        settings,
        user_repository=fake_repository,
        token_issuer=token_issuer,
        internal_service_token="",
    )

    response = app.test_client().get("/internal/usuarios/1", headers={"X-Service-Token": ""})

    assert response.status_code == 401
