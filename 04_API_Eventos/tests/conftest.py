"""Fixtures compartidas del servicio Eventos: claves ES256 de prueba y tokens firmados."""

from __future__ import annotations

import datetime as dt

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"
INTERNAL_TOKEN = "token-interno-de-prueba-0123456789"


@pytest.fixture(scope="session")
def jwt_keys() -> tuple[str, str]:
    """Par ECDSA P-256 de prueba; la clave privada nunca sale de los tests."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private_pem, public_pem


@pytest.fixture(scope="session")
def service_env(jwt_keys) -> dict[str, str]:
    """Entorno mínimo válido del servicio, sin base de datos."""
    _, public_pem = jwt_keys
    return {
        "JWT_PUBLIC_KEY": public_pem,
        "JWT_ISSUER": ISSUER,
        "JWT_AUDIENCE": AUDIENCE,
        "INTERNAL_SERVICE_TOKEN": INTERNAL_TOKEN,
    }


@pytest.fixture(scope="session")
def make_token(jwt_keys):
    """Fabrica un JWT ES256 con rol y sujeto; permite sobrescribir claims para casos negativos."""
    private_pem, _ = jwt_keys

    def build(role: str = "CLIENTE", subject: str = "7", **overrides) -> str:
        now = dt.datetime.now(tz=dt.timezone.utc)
        claims = {
            "sub": subject,
            "rol": role,
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + dt.timedelta(minutes=30),
        }
        claims.update(overrides)
        return jwt.encode(claims, private_pem, algorithm="ES256")

    return build
