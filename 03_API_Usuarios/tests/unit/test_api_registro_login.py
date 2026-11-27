"""Contratos HTTP de registro y login con repositorio en memoria (sin red ni BD)."""

import json

from eventpass_common.auth import JwtVerifier

ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"

REGISTER_BODY = {
    "nombre": "Ana Pérez",
    "correo": "Ana@Example.com",
    "password": "ClaveSegura123",
}


def register(client, **overrides):
    body = {**REGISTER_BODY, **overrides}
    return client.post("/api/registro", json=body)


def login(client, correo="ana@example.com", password="ClaveSegura123"):
    return client.post("/api/login", json={"correo": correo, "password": password})


def test_registro_creates_a_client_and_returns_public_representation(api_client):
    response = register(api_client)

    assert response.status_code == 201
    assert response.get_json() == {
        "id": 1,
        "nombre": "Ana Pérez",
        "correo": "ana@example.com",
        "rol": "CLIENTE",
    }


def test_registro_response_never_exposes_password_or_hash(api_client):
    response = register(api_client)

    text = response.get_data(as_text=True)
    assert "ClaveSegura123" not in text
    assert "argon2" not in text
    assert "password" not in response.get_json()


def test_duplicate_email_returns_conflict_with_uniform_body(api_client, fake_repository):
    register(api_client)

    response = register(api_client, correo="ANA@example.com")

    assert response.status_code == 409
    body = response.get_json()
    assert body["code"] == "CONFLICT"
    assert set(body) == {"code", "message", "request_id"}
    assert len(fake_repository.users) == 1


def test_privilege_escalation_is_rejected_without_creating_a_user(api_client, fake_repository):
    response = register(api_client, rol="ADMIN")

    assert response.status_code == 400
    assert response.get_json()["code"] == "BAD_REQUEST"
    assert fake_repository.users == []


def test_short_password_is_rejected_without_creating_a_user(api_client, fake_repository):
    response = register(api_client, password="corta")

    assert response.status_code == 400
    assert fake_repository.users == []


def test_missing_client_role_fails_closed_with_503(roles_without_client, fake_repository):
    response = roles_without_client.post("/api/registro", json=REGISTER_BODY)

    assert response.status_code == 503
    assert response.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"
    assert fake_repository.users == []


def test_login_returns_bearer_token_verifiable_with_public_key(api_client, ec_public_pem):
    register(api_client)

    response = login(api_client)

    assert response.status_code == 200
    body = response.get_json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 1800
    principal = JwtVerifier(ec_public_pem, ISSUER, AUDIENCE).verify(body["access_token"])
    assert principal.user_id == 1
    assert principal.role == "CLIENTE"


def test_wrong_password_and_unknown_user_share_the_same_rejection(api_client):
    register(api_client)

    wrong_password = login(api_client, password="ClaveIncorrecta999")
    unknown_user = login(api_client, correo="nadie@example.com")

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.get_json()["code"] == "UNAUTHORIZED"
    assert wrong_password.get_json()["message"] == unknown_user.get_json()["message"]
    assert "access_token" not in wrong_password.get_json()


def test_inactive_user_is_rejected_like_wrong_credentials(api_client, fake_repository):
    register(api_client)
    fake_repository.set_estado("ana@example.com", "INACTIVO")

    inactive = login(api_client)
    unknown_user = login(api_client, correo="nadie@example.com")

    assert inactive.status_code == 401
    assert inactive.get_json()["message"] == unknown_user.get_json()["message"]


def test_login_requires_correo_and_password(api_client):
    response = api_client.post("/api/login", json={"correo": "ana@example.com"})

    assert response.status_code == 400
    assert response.get_json()["code"] == "BAD_REQUEST"


def test_passwords_and_tokens_never_reach_the_logs(api_client, capsys, caplog):
    register(api_client)
    issued = login(api_client).get_json()["access_token"]
    login(api_client, password="ClaveIncorrecta999")

    stdout = capsys.readouterr().out
    captured = stdout + caplog.text
    for secret in ("ClaveSegura123", "ClaveIncorrecta999", issued):
        assert secret not in captured
    for line in stdout.splitlines():
        json.loads(line)
