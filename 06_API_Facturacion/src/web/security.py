"""Autenticación de la capa HTTP: JWT de usuario y token de servicio interno (provisional)."""

from __future__ import annotations

import hmac

from eventpass_common.auth import JwtVerifier, Principal, extract_bearer_token
from eventpass_common.errors import DependencyUnavailableError, UnauthorizedError

SERVICE_TOKEN_HEADER = "X-Service-Token"


def authenticate(verifier: JwtVerifier | None, authorization_header: str | None) -> Principal:
    if verifier is None:
        raise DependencyUnavailableError()
    return verifier.verify(extract_bearer_token(authorization_header))


def require_service_token(expected: str | None, provided: str | None) -> None:
    """Compara en tiempo constante; sin token configurado la ruta interna queda cerrada."""
    if not expected or not provided:
        raise UnauthorizedError()
    if not hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8")):
        raise UnauthorizedError()
