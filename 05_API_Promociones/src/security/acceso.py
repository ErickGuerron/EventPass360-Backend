"""Control de acceso del servicio: ADMIN con JWT verificado y token de servicio interno."""

from __future__ import annotations

import hmac

from eventpass_common.auth import JwtVerifier, Principal, extract_bearer_token
from eventpass_common.errors import ForbiddenError, UnauthorizedError

ROL_ADMIN = "ADMIN"


def exigir_admin(authorization: str | None, verificador: JwtVerifier | None) -> Principal:
    """401 sin token válido o sin verificador configurado; 403 si el rol no es ADMIN."""
    if verificador is None:
        raise UnauthorizedError()
    principal = verificador.verify(extract_bearer_token(authorization))
    if principal.role != ROL_ADMIN:
        raise ForbiddenError()
    return principal


def exigir_token_interno(recibido: str | None, esperado: str | None) -> None:
    """Cierre seguro: sin token configurado o distinto del recibido, 401.

    La comparación usa tiempo constante para no revelar el token por temporización.
    """
    if not esperado or not recibido:
        raise UnauthorizedError()
    if not hmac.compare_digest(recibido.encode("utf-8"), esperado.encode("utf-8")):
        raise UnauthorizedError()
