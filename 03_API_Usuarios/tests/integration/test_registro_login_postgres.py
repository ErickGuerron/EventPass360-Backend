"""Registro y login contra PostgreSQL real. Requiere TEST_DATABASE_URL con el esquema ya preparado.

Cada prueba usa correos únicos y no borra datos: la BD de pruebas debe ser desechable.
"""

import os
import uuid

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eventpass_common.config import load_service_settings
from src.bootstrap import create_app
from src.infrastructure.security.token_issuer import Es256TokenIssuer

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="TEST_DATABASE_URL no configurada: no hay PostgreSQL de pruebas disponible",
    ),
]

PASSWORD = "ClaveSegura123"


@pytest.fixture(scope="module")
def client():
    key = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    settings = load_service_settings(
        "usuarios",
        5001,
        env={"DATABASE_URL": TEST_DATABASE_URL},
    )
    issuer = Es256TokenIssuer(key, issuer="eventpass360-usuarios", audience="eventpass360-api")
    return create_app(settings, token_issuer=issuer).test_client()


def unique_email():
    return f"prueba-{uuid.uuid4().hex[:12]}@example.com"


def register(client, correo, **extra):
    return client.post(
        "/api/registro",
        json={"nombre": "Cliente de prueba", "correo": correo, "password": PASSWORD, **extra},
    )


def login(client, correo, password=PASSWORD):
    return client.post("/api/login", json={"correo": correo, "password": password})


def test_registro_then_login_issues_a_token(client):
    correo = unique_email()

    created = register(client, correo)
    issued = login(client, correo)

    assert created.status_code == 201, created.get_json()
    assert created.get_json()["rol"] == "CLIENTE"
    assert issued.status_code == 200
    assert issued.get_json()["token_type"] == "Bearer"


def test_duplicate_email_in_any_case_returns_conflict(client):
    correo = unique_email()
    assert register(client, correo).status_code == 201

    response = register(client, correo.upper())

    assert response.status_code == 409
    assert response.get_json()["code"] == "CONFLICT"


def test_elevated_role_is_rejected_and_no_user_is_created(client):
    correo = unique_email()

    rejected = register(client, correo, rol="ADMIN")
    attempt = login(client, correo)

    assert rejected.status_code == 400
    assert attempt.status_code == 401


def test_wrong_password_is_rejected_with_generic_unauthorized(client):
    correo = unique_email()
    register(client, correo)

    wrong = login(client, correo, password="ClaveIncorrecta999")
    unknown = login(client, unique_email())

    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.get_json()["message"] == unknown.get_json()["message"]
