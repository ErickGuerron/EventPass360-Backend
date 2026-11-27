"""Fixtures compartidas: claves JWT ES256 generadas en memoria por sesión."""

from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tests.constantes import AUDIENCE, ISSUER


@pytest.fixture(scope="session")
def claves_jwt() -> tuple[str, str]:
    privada = ec.generate_private_key(ec.SECP256R1())
    privada_pem = privada.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    publica_pem = (
        privada.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return privada_pem, publica_pem


@pytest.fixture
def emitir_token(claves_jwt):
    privada_pem, _ = claves_jwt

    def emitir(*, rol: str = "ADMIN", expira_en: int = 300, aud: str = AUDIENCE) -> str:
        ahora = int(time.time())
        claims = {
            "sub": "1",
            "rol": rol,
            "iat": ahora,
            "exp": ahora + expira_en,
            "iss": ISSUER,
            "aud": aud,
        }
        return jwt.encode(claims, privada_pem, algorithm="ES256")

    return emitir


@pytest.fixture
def cabecera_admin(emitir_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {emitir_token(rol='ADMIN')}"}
