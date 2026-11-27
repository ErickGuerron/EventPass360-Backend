"""Emisión ES256 de JWT de Usuarios, verificada con el verificador compartido."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from eventpass_common.auth import JwtVerifier
from eventpass_common.errors import UnauthorizedError
from src.infrastructure.security.token_issuer import Es256TokenIssuer

ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"
NOW = datetime.now(timezone.utc)


def build_issuer(private_pem, now=NOW):
    return Es256TokenIssuer(private_pem, issuer=ISSUER, audience=AUDIENCE, clock=lambda: now)


def test_issued_token_is_accepted_by_shared_verifier(ec_private_pem, ec_public_pem):
    issued = build_issuer(ec_private_pem).issue(user_id=7, role="CLIENTE")

    principal = JwtVerifier(ec_public_pem, ISSUER, AUDIENCE).verify(issued.access_token)

    assert principal.user_id == 7
    assert principal.role == "CLIENTE"


def test_claims_and_lifetime_match_the_contract(ec_private_pem, ec_public_pem):
    issued = build_issuer(ec_private_pem).issue(user_id=7, role="CLIENTE")

    claims = jwt.decode(
        issued.access_token,
        ec_public_pem,
        algorithms=["ES256"],
        audience=AUDIENCE,
        issuer=ISSUER,
    )

    assert claims["sub"] == "7"
    assert claims["rol"] == "CLIENTE"
    assert claims["iat"] == int(NOW.timestamp())
    assert claims["exp"] - claims["iat"] == 1800
    assert issued.expires_in == 1800
    assert jwt.get_unverified_header(issued.access_token)["alg"] == "ES256"


def test_token_for_another_audience_is_rejected(ec_private_pem, ec_public_pem):
    issued = build_issuer(ec_private_pem).issue(user_id=7, role="CLIENTE")

    with pytest.raises(UnauthorizedError):
        JwtVerifier(ec_public_pem, ISSUER, "otra-audiencia").verify(issued.access_token)


def test_expired_token_is_rejected(ec_private_pem, ec_public_pem):
    issued = build_issuer(ec_private_pem, now=NOW - timedelta(hours=2)).issue(
        user_id=7, role="CLIENTE"
    )

    with pytest.raises(UnauthorizedError):
        JwtVerifier(ec_public_pem, ISSUER, AUDIENCE).verify(issued.access_token)
