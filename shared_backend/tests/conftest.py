import datetime as dt

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

ISSUER = "eventpass-usuarios"
AUDIENCE = "eventpass-api"


@pytest.fixture(scope="session")
def ec_keys():
    """Par ECDSA P-256 para ES256, el único algoritmo aceptado por los verificadores."""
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


def make_claims(**overrides):
    now = dt.datetime.now(tz=dt.timezone.utc)
    claims = {
        "sub": "7",
        "rol": "CLIENTE",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + dt.timedelta(minutes=30),
    }
    claims.update(overrides)
    return claims
