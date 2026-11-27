"""Configuración propia de Compras para los servicios upstream (Eventos y Promociones)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_EVENTS_URL = "http://127.0.0.1:5002"
DEFAULT_PROMOTIONS_URL = "http://127.0.0.1:5003"


@dataclass(frozen=True, slots=True)
class UpstreamSettings:
    events_url: str
    promotions_url: str
    internal_service_token: str | None


def load_upstream_settings(env: Mapping[str, str]) -> UpstreamSettings:
    """Lee URLs y token interno. El token es provisional y se documenta como decisión pendiente."""
    return UpstreamSettings(
        events_url=_read(env, "EVENTOS_URL", DEFAULT_EVENTS_URL),
        promotions_url=_read(env, "PROMOCIONES_URL", DEFAULT_PROMOTIONS_URL),
        internal_service_token=_read(env, "INTERNAL_SERVICE_TOKEN", "") or None,
    )


def _read(env: Mapping[str, str], key: str, default: str) -> str:
    return env.get(key, "").strip() or default
