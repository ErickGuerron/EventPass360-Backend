"""URLs internas de los servicios. Las define el operador, nunca el cliente."""

from __future__ import annotations

import os
from collections.abc import Mapping

from eventpass_common.config import ConfigurationError

UPSTREAM_NAMES = ("compras", "usuarios", "eventos", "promociones", "facturacion")
_DEFAULT_PORTS = {
    "compras": 5000,
    "usuarios": 5001,
    "eventos": 5002,
    "promociones": 5003,
    "facturacion": 5004,
}


def load_upstream_urls(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Lee ``<SERVICIO>_BASE_URL`` por servicio; por defecto loopback y puertos académicos."""
    source = os.environ if env is None else env
    urls: dict[str, str] = {}
    for name in UPSTREAM_NAMES:
        key = f"{name.upper()}_BASE_URL"
        default = f"http://127.0.0.1:{_DEFAULT_PORTS[name]}"
        value = (source.get(key) or default).strip().rstrip("/")
        if not value.startswith(("http://", "https://")):
            raise ConfigurationError(f"{key} debe comenzar por http:// o https://")
        urls[name] = value
    return urls
