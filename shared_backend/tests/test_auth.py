import datetime as dt

import jwt
import pytest
from eventpass_common.auth import JwtVerifier, extract_bearer_token
from eventpass_common.errors import UnauthorizedError
from tests.conftest import AUDIENCE, ISSUER, make_claims


@pytest.fixture
def verifier(rsa_keys):
    _, public_pem = rsa_keys
    return JwtVerifier(public_pem, issuer=ISSUER, audience=AUDIENCE)


def test_valid_token_yields_principal(rsa_keys, verifier):
    private_pem, _ = rsa_keys
    token = jwt.encode(make_claims(), private_pem, algorithm="RS256")

    principal = verifier.verify(token)

    assert principal.user_id == 7
    assert principal.role == "CLIENTE"


def test_expired_token_is_rejected(rsa_keys, verifier):
    private_pem, _ = rsa_keys
    past = dt.datetime.now(tz=dt.timezone.utc) - dt.timedelta(hours=2)
    token = jwt.encode(
        make_claims(iat=past, exp=past + dt.timedelta(minutes=1)), private_pem, algorithm="RS256"
    )

    with pytest.raises(UnauthorizedError):
        verifier.verify(token)


def test_wrong_audience_is_rejected(rsa_keys, verifier):
    private_pem, _ = rsa_keys
    token = jwt.encode(make_claims(aud="otra-api"), private_pem, algorithm="RS256")

    with pytest.raises(UnauthorizedError):
        verifier.verify(token)


def test_symmetric_algorithm_is_rejected_by_algorithm_allowlist(verifier):
    forged = jwt.encode(
        make_claims(rol="ADMIN"), "secreto-simetrico-atacante-de-prueba-32b", algorithm="HS256"
    )

    with pytest.raises(UnauthorizedError):
        verifier.verify(forged)


def test_token_without_role_claim_is_rejected(rsa_keys, verifier):
    private_pem, _ = rsa_keys
    claims = make_claims()
    del claims["rol"]
    token = jwt.encode(claims, private_pem, algorithm="RS256")

    with pytest.raises(UnauthorizedError):
        verifier.verify(token)


@pytest.mark.parametrize(
    "header",
    [None, "", "Basic abc", "Bearer", "Bearer   "],
)
def test_malformed_authorization_header_is_unauthorized(header):
    with pytest.raises(UnauthorizedError):
        extract_bearer_token(header)


def test_bearer_token_is_extracted():
    assert extract_bearer_token("Bearer abc.def.ghi") == "abc.def.ghi"
