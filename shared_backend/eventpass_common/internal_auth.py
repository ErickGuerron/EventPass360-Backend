"""Autenticación de las rutas /internal con token de servicio comparado en tiempo constante."""

from __future__ import annotations

import hmac

from eventpass_common.errors import UnauthorizedError

SERVICE_TOKEN_HEADER = "X-Service-Token"


class InternalServiceGuard:
    """Fallo cerrado: sin token configurado, ninguna petición interna pasa."""

    def __init__(self, expected_token: str | None) -> None:
        self._expected = expected_token

    def require(self, presented_token: str | None) -> None:
        if self._expected is None or presented_token is None:
            raise UnauthorizedError()
        if not hmac.compare_digest(presented_token.encode(), self._expected.encode()):
            raise UnauthorizedError()
