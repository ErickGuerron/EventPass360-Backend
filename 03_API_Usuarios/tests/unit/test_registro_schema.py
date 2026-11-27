"""Validación de la entrada de registro: formato, normalización y rechazo de privilegios."""

import pytest
from eventpass_common.errors import BadRequestError
from src.features.registro.schema import RegisterCommand, parse_register_body


def valid_body(**overrides):
    body = {"nombre": "Ana Pérez", "correo": "ana@example.com", "password": "ClaveSegura123"}
    body.update(overrides)
    return body


def test_valid_body_is_normalized_and_email_is_lowercased():
    command = parse_register_body(
        {"nombre": "  Ana Pérez ", "correo": " Ana@Example.COM ", "password": "12345678"}
    )

    assert command == RegisterCommand(
        nombre="Ana Pérez", correo="ana@example.com", password="12345678"
    )


def test_password_is_not_trimmed_and_must_have_eight_characters():
    with pytest.raises(BadRequestError) as error:
        parse_register_body(valid_body(password="1234567"))

    assert error.value.code == "BAD_REQUEST"
    assert "8 caracteres" in error.value.message


@pytest.mark.parametrize(
    "field", ["rol", "rol_id", "role", "estado", "is_admin", "id", "created_at"]
)
def test_privilege_or_unknown_fields_are_rejected(field):
    with pytest.raises(BadRequestError) as error:
        parse_register_body(valid_body(**{field: "ADMIN"}))

    assert error.value.code == "BAD_REQUEST"


@pytest.mark.parametrize("field", ["nombre", "correo", "password"])
def test_missing_field_is_rejected(field):
    body = valid_body()
    del body[field]

    with pytest.raises(BadRequestError):
        parse_register_body(body)


@pytest.mark.parametrize("field", ["nombre", "correo"])
def test_blank_text_field_is_rejected(field):
    with pytest.raises(BadRequestError):
        parse_register_body(valid_body(**{field: "   "}))


@pytest.mark.parametrize("payload", [None, [], "texto", 42])
def test_body_must_be_a_json_object(payload):
    with pytest.raises(BadRequestError):
        parse_register_body(payload)


@pytest.mark.parametrize("correo", ["sin-arroba", "a@b", "a b@example.com", "a@@example.com"])
def test_malformed_email_is_rejected(correo):
    with pytest.raises(BadRequestError):
        parse_register_body(valid_body(correo=correo))


def test_name_longer_than_column_limit_is_rejected():
    with pytest.raises(BadRequestError):
        parse_register_body(valid_body(nombre="a" * 121))


def test_non_string_password_is_rejected():
    with pytest.raises(BadRequestError):
        parse_register_body(valid_body(password=12345678))
