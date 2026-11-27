"""CORS del gateway: solo orígenes explícitos. Sin comodín y sin credenciales por cookie.

El front envía el token en la cabecera Authorization, así que basta con devolver el origen
permitido. Los orígenes se configuran con CORS_ALLOWED_ORIGINS (separados por comas).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from eventpass_common.config import ConfigurationError
from flask import Flask, Response, request

CORS_ORIGINS_VARIABLE = "CORS_ALLOWED_ORIGINS"
DEFAULT_ALLOWED_ORIGINS = ("http://localhost:8081", "http://127.0.0.1:8081")
ALLOWED_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
ALLOWED_HEADERS = "Authorization, Content-Type, X-Request-ID"
EXPOSED_HEADERS = "Content-Disposition, X-Request-ID"
PREFLIGHT_MAX_AGE = "600"


def load_allowed_origins(env: Mapping[str, str] | None = None) -> frozenset[str]:
    """Lee los orígenes permitidos. Sin variable se usan los de desarrollo del front (8081)."""
    source = os.environ if env is None else env
    raw = (source.get(CORS_ORIGINS_VARIABLE) or "").strip()
    if not raw:
        return frozenset(DEFAULT_ALLOWED_ORIGINS)
    origins: set[str] = set()
    for item in raw.split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        if origin == "*" or not origin.startswith(("http://", "https://")):
            raise ConfigurationError(
                f"{CORS_ORIGINS_VARIABLE} debe listar orígenes http(s) explícitos, sin '*'"
            )
        origins.add(origin)
    return frozenset(origins)


def install_cors(app: Flask, allowed_origins: frozenset[str]) -> None:
    @app.before_request
    def answer_preflight() -> Response | None:
        if request.method != "OPTIONS" or "Access-Control-Request-Method" not in request.headers:
            return None
        origin = request.headers.get("Origin")
        if origin not in allowed_origins:
            return Response(status=403)
        response = Response(status=204)
        response.headers["Access-Control-Max-Age"] = PREFLIGHT_MAX_AGE
        response.headers["Access-Control-Allow-Methods"] = ALLOWED_METHODS
        response.headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
        return _allow_origin(response, origin)

    @app.after_request
    def add_cors_headers(response: Response) -> Response:
        origin = request.headers.get("Origin")
        if origin in allowed_origins:
            _allow_origin(response, origin)
            response.headers["Access-Control-Expose-Headers"] = EXPOSED_HEADERS
        return response


def _allow_origin(response: Response, origin: str | None) -> Response:
    response.headers["Access-Control-Allow-Origin"] = origin or ""
    vary = response.headers.get("Vary", "")
    if "Origin" not in vary:
        response.headers["Vary"] = f"{vary}, Origin".strip(", ")
    return response
