"""Configuración específica de Eventos que no pertenece a shared_backend (token interno)."""

from __future__ import annotations

from collections.abc import Mapping

from eventpass_common.config import ConfigurationError

INTERNAL_TOKEN_ENV = "INTERNAL_SERVICE_TOKEN"
MIN_INTERNAL_TOKEN_LENGTH = 16


def load_internal_service_token(source: Mapping[str, str]) -> str | None:
    """Token de servicio para /internal. Ausente o vacío deja la API cerrada (401).

    Mecanismo provisional: el token compartido es una decisión pendiente, no el diseño final.
    """
    raw = source.get(INTERNAL_TOKEN_ENV, "").strip()
    if not raw:
        return None
    if len(raw) < MIN_INTERNAL_TOKEN_LENGTH:
        raise ConfigurationError(
            f"{INTERNAL_TOKEN_ENV} debe tener al menos {MIN_INTERNAL_TOKEN_LENGTH} caracteres"
        )
    return raw
