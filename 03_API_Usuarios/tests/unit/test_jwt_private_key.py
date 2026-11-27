"""Carga de JWT_PRIVATE_KEY: falla cerrado y no revela el valor recibido."""

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from eventpass_common.config import ConfigurationError
from src.infrastructure.security.jwt_private_key import load_jwt_private_key


def test_missing_key_fails_closed():
    with pytest.raises(ConfigurationError, match="JWT_PRIVATE_KEY"):
        load_jwt_private_key({})


def test_escaped_newlines_are_converted_to_a_loadable_pem(ec_private_pem):
    one_line = ec_private_pem.strip().replace("\n", "\\n")

    pem = load_jwt_private_key({"JWT_PRIVATE_KEY": one_line})

    assert pem == ec_private_pem.strip()
    serialization.load_pem_private_key(pem.encode(), password=None)


def test_rsa_key_is_rejected():
    rsa_pem = (
        rsa.generate_private_key(public_exponent=65537, key_size=2048)
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )

    with pytest.raises(ConfigurationError):
        load_jwt_private_key({"JWT_PRIVATE_KEY": rsa_pem})


def test_curve_other_than_p256_is_rejected():
    p384_pem = (
        ec.generate_private_key(ec.SECP384R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )

    with pytest.raises(ConfigurationError):
        load_jwt_private_key({"JWT_PRIVATE_KEY": p384_pem})


def test_invalid_value_error_does_not_echo_the_secret():
    with pytest.raises(ConfigurationError) as error:
        load_jwt_private_key({"JWT_PRIVATE_KEY": "SECRETO-NO-ES-PEM"})

    assert "SECRETO" not in str(error.value)
