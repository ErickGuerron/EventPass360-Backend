"""Configuración de Compras para sus upstream: Eventos, Promociones, Usuarios y Facturación."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_EVENTS_URL = "http://127.0.0.1:5002"
DEFAULT_PROMOTIONS_URL = "http://127.0.0.1:5003"
DEFAULT_USERS_URL = "http://127.0.0.1:5001"
DEFAULT_INVOICES_URL = "http://127.0.0.1:5004"


@dataclass(frozen=True, slots=True)
class UpstreamSettings:
    events_url: str
    promotions_url: str
    internal_service_token: str | None
    users_url: str = DEFAULT_USERS_URL
    invoices_url: str = DEFAULT_INVOICES_URL


def load_upstream_settings(env: Mapping[str, str]) -> UpstreamSettings:
    """Lee URLs y token interno. Sin token configurado, las llamadas internas fallan cerradas."""
    return UpstreamSettings(
        events_url=_read(env, "EVENTOS_BASE_URL", DEFAULT_EVENTS_URL),
        promotions_url=_read(env, "PROMOCIONES_BASE_URL", DEFAULT_PROMOTIONS_URL),
        internal_service_token=_read(env, "INTERNAL_SERVICE_TOKEN", "") or None,
        users_url=_read(env, "USUARIOS_BASE_URL", DEFAULT_USERS_URL),
        invoices_url=_read(env, "FACTURACION_BASE_URL", DEFAULT_INVOICES_URL),
    )


def _read(env: Mapping[str, str], key: str, default: str) -> str:
    return env.get(key, "").strip() or default
