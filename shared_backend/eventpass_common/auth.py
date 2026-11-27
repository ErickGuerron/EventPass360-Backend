"""Verificación de JWT emitidos por Usuarios (sin emisión ni reglas de roles)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import jwt

from eventpass_common.errors import UnauthorizedError

ALLOWED_ALGORITHM = "RS256"
_REQUIRED_CLAIMS = ["exp", "iat", "sub", "iss", "aud"]


@dataclass(frozen=True, slots=True)
class Principal:
    """Identidad verificada del llamante. El rol llega firmado en el token."""

    user_id: int
    role: str


def extract_bearer_token(authorization_header: str | None) -> str:
    """Extrae el token de una cabecera ``Authorization: Bearer <token>``."""
    if not authorization_header:
        raise UnauthorizedError()
    scheme, _, token = authorization_header.partition(" ")
    if scheme != "Bearer" or not token.strip():
        raise UnauthorizedError()
    return token.strip()


class JwtVerifier:
    """Verifica firma, algoritmo fijado, expiración, emisor y audiencia."""

    def __init__(self, public_key_pem: str, issuer: str, audience: str) -> None:
        self._public_key = public_key_pem
        self._issuer = issuer
        self._audience = audience

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self._public_key,
                algorithms=[ALLOWED_ALGORITHM],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": _REQUIRED_CLAIMS},
            )
        except jwt.PyJWTError as exc:
            raise UnauthorizedError() from exc
        return _principal_from_claims(claims)


def _principal_from_claims(claims: dict[str, Any]) -> Principal:
    subject = claims.get("sub")
    role = claims.get("rol")
    if not isinstance(subject, str) or not subject.isdigit():
        raise UnauthorizedError()
    if not isinstance(role, str) or not role:
        raise UnauthorizedError()
    return Principal(user_id=int(subject), role=role)
