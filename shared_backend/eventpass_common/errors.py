"""Jerarquía de errores HTTP controlados y contrato JSON uniforme."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """Error que se traduce a una respuesta HTTP con código estable."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    default_message: str = "Error interno del servidor"

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.message = message or self.default_message
        self.code = code or self.code
        super().__init__(self.message)


class BadRequestError(ApiError):
    status_code = 400
    code = "BAD_REQUEST"
    default_message = "Solicitud mal formada"


class UnauthorizedError(ApiError):
    status_code = 401
    code = "UNAUTHORIZED"
    default_message = "Token ausente, inválido o vencido"


class ForbiddenError(ApiError):
    status_code = 403
    code = "FORBIDDEN"
    default_message = "Operación no permitida para este usuario"


class NotFoundError(ApiError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "Recurso inexistente"


class ConflictError(ApiError):
    status_code = 409
    code = "CONFLICT"
    default_message = "Conflicto con el estado actual del recurso"


class TooManyRequestsError(ApiError):
    status_code = 429
    code = "RATE_LIMITED"
    default_message = "Demasiadas solicitudes"


class UpstreamInvalidError(ApiError):
    status_code = 502
    code = "UPSTREAM_INVALID"
    default_message = "Respuesta inválida de un servicio interno"


class DependencyUnavailableError(ApiError):
    status_code = 503
    code = "DEPENDENCY_UNAVAILABLE"
    default_message = "Servicio no disponible temporalmente"


class DependencyTimeoutError(ApiError):
    status_code = 504
    code = "DEPENDENCY_TIMEOUT"
    default_message = "Tiempo de espera agotado con un servicio interno"


def error_body(code: str, message: str, request_id: str | None) -> dict[str, Any]:
    """Construye el cuerpo de error uniforme: code, message y request_id."""
    return {"code": code, "message": message, "request_id": request_id}
