"""Configuración tipada de cada proceso, cargada desde variables de entorno."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

_VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR"})
_POSTGRES_URL_PREFIX = "postgresql+psycopg://"


class ConfigurationError(RuntimeError):
    """Configuración obligatoria ausente o inválida."""


@dataclass(frozen=True, slots=True)
class ServiceSettings:
    """Parámetros de arranque de un proceso. Cada servicio posee su propia instancia."""

    service_name: str
    host: str
    port: int
    log_level: str
    database_url: str | None
    database_pool_size: int
    jwt_public_key: str | None
    jwt_issuer: str | None
    jwt_audience: str | None


def load_service_settings(
    service_name: str,
    default_port: int,
    env: Mapping[str, str] | None = None,
) -> ServiceSettings:
    """Lee y valida la configuración de un proceso.

    Las variables se prefijan con el nombre del servicio cuando corresponde
    (p. ej. ``COMPRAS_PORT``) para evitar colisiones en un mismo entorno.
    """
    source = os.environ if env is None else env
    prefix = service_name.upper()

    port = _read_int(source, f"{prefix}_PORT", default_port, minimum=1, maximum=65535)
    pool_size = _read_int(source, "DATABASE_POOL_SIZE", 5, minimum=1, maximum=10)
    log_level = _read_text(source, "LOG_LEVEL", "INFO").upper()
    if log_level not in _VALID_LOG_LEVELS:
        raise ConfigurationError("LOG_LEVEL debe ser DEBUG, INFO, WARNING o ERROR")

    database_url = _read_optional(source, "DATABASE_URL")
    if database_url is not None and not database_url.startswith(_POSTGRES_URL_PREFIX):
        raise ConfigurationError("DATABASE_URL debe usar el driver postgresql+psycopg://")

    return ServiceSettings(
        service_name=service_name,
        host=_read_text(source, f"{prefix}_HOST", "127.0.0.1"),
        port=port,
        log_level=log_level,
        database_url=database_url,
        database_pool_size=pool_size,
        jwt_public_key=_read_pem(source, "JWT_PUBLIC_KEY"),
        jwt_issuer=_read_optional(source, "JWT_ISSUER"),
        jwt_audience=_read_optional(source, "JWT_AUDIENCE"),
    )


def _read_optional(source: Mapping[str, str], key: str) -> str | None:
    value = source.get(key, "").strip()
    return value or None


def _read_pem(source: Mapping[str, str], key: str) -> str | None:
    """Lee una clave PEM de una sola línea, donde los saltos aparecen como ``\\n`` literal."""
    value = _read_optional(source, key)
    if value is None:
        return None
    return value.replace("\\n", "\n")


def _read_text(source: Mapping[str, str], key: str, default: str) -> str:
    return _read_optional(source, key) or default


def _read_int(
    source: Mapping[str, str], key: str, default: int, *, minimum: int, maximum: int
) -> int:
    raw = _read_optional(source, key)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{key} debe ser un entero") from exc
    if not minimum <= value <= maximum:
        raise ConfigurationError(f"{key} debe estar entre {minimum} y {maximum}")
    return value
