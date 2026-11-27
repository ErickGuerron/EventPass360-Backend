"""Emisión de JWT ES256 para el servicio Usuarios (verificador en eventpass_common)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import jwt
from eventpass_common.errors import DependencyUnavailableError

from src.ports import IssuedToken

ALGORITHM = "ES256"
TOKEN_LIFETIME = timedelta(minutes=30)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Es256TokenIssuer:
    """Firma tokens con la clave privada del servicio; el rol viaja firmado en el claim ``rol``."""

    def __init__(
        self,
        private_key_pem: str,
        *,
        issuer: str,
        audience: str,
        lifetime: timedelta = TOKEN_LIFETIME,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._private_key = private_key_pem
        self._issuer = issuer
        self._audience = audience
        self._lifetime = lifetime
        self._clock = clock

    def issue(self, *, user_id: int, role: str) -> IssuedToken:
        now = self._clock()
        claims = {
            "sub": str(user_id),
            "rol": role,
            "iss": self._issuer,
            "aud": self._audience,
            "iat": int(now.timestamp()),
            "exp": int((now + self._lifetime).timestamp()),
        }
        token = jwt.encode(claims, self._private_key, algorithm=ALGORITHM)
        return IssuedToken(access_token=token, expires_in=int(self._lifetime.total_seconds()))


class UnavailableTokenIssuer:
    """Sustituto seguro cuando no hay clave: el login responde 503 en lugar de emitir tokens."""

    def issue(self, *, user_id: int, role: str) -> IssuedToken:
        raise DependencyUnavailableError("Emisión de tokens no configurada")
