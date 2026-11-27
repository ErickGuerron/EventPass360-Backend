"""Sondas HTTP /health/live y /health/ready con urllib (sin proxies del entorno)."""

from __future__ import annotations

import urllib.error
import urllib.request

LIVE_PATH = "/health/live"
READY_PATH = "/health/ready"
DEFAULT_PROBE_TIMEOUT = 2.0
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _probe_host(host: str) -> str:
    return "127.0.0.1" if host in ("0.0.0.0", "") else host


def probe_status(
    host: str, port: int, path: str, timeout: float = DEFAULT_PROBE_TIMEOUT
) -> int | None:
    """Código HTTP de la sonda, o None si no hay respuesta (conexión rechazada, timeout)."""
    url = f"http://{_probe_host(host)}:{port}{path}"
    try:
        with _NO_PROXY.open(url, timeout=timeout) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except (urllib.error.URLError, OSError, ValueError):
        return None
