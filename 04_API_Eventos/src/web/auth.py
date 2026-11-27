"""Autorización HTTP: JWT verificado con la configuración del servicio y rol ADMIN para escrituras.

Falla cerrada: sin verificador configurado (clave, emisor o audiencia ausentes) toda petición
protegida responde 401.
"""

from __future__ import annotations

from eventpass_common.auth import JwtVerifier, Principal, extract_bearer_token
from eventpass_common.errors import ForbiddenError, UnauthorizedError

ROLE_ADMIN = "ADMIN"


class Authenticator:
    def __init__(self, verifier: JwtVerifier | None) -> None:
        self._verifier = verifier

    def authenticate(self, authorization_header: str | None) -> Principal:
        token = extract_bearer_token(authorization_header)
        if self._verifier is None:
            raise UnauthorizedError()
        return self._verifier.verify(token)

    def require_admin(self, authorization_header: str | None) -> Principal:
        principal = self.authenticate(authorization_header)
        if principal.role != ROLE_ADMIN:
            raise ForbiddenError()
        return principal
