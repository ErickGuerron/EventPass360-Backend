"""Fábrica base de aplicaciones Flask: logging, correlación, errores y configuración común."""

from __future__ import annotations

import logging
import re
import time
import uuid

from flask import Flask, Response, g, jsonify, request
from werkzeug.exceptions import HTTPException

from eventpass_common.config import ServiceSettings
from eventpass_common.errors import ApiError, error_body
from eventpass_common.structured_logging import configure_logging

SETTINGS_KEY = "EVENTPASS_SETTINGS"
REQUEST_ID_HEADER = "X-Request-ID"
MAX_CONTENT_LENGTH_BYTES = 1024 * 1024
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_HTTP_ERROR_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 413: "PAYLOAD_TOO_LARGE"}
access_logger = logging.getLogger("eventpass.access")
error_logger = logging.getLogger("eventpass.errors")


def create_flask_app(settings: ServiceSettings) -> Flask:
    """Crea la aplicación con configuración explícita; el modo depuración queda desactivado."""
    configure_logging(settings.service_name, settings.log_level)
    app = Flask(settings.service_name)
    app.config.update(
        DEBUG=False,
        TESTING=False,
        PROPAGATE_EXCEPTIONS=False,
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH_BYTES,
        JSON_SORT_KEYS=False,
    )
    app.config[SETTINGS_KEY] = settings
    _install_request_context(app)
    _register_error_handlers(app)
    return app


def get_settings(app: Flask) -> ServiceSettings:
    settings = app.config.get(SETTINGS_KEY)
    if not isinstance(settings, ServiceSettings):
        raise RuntimeError("La aplicación no fue creada con create_flask_app")
    return settings


def current_request_id() -> str | None:
    return g.get("request_id")


def _install_request_context(app: Flask) -> None:
    @app.before_request
    def start_request() -> None:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        g.request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        g.request_started_at = time.perf_counter()

    @app.after_request
    def finish_request(response: Response) -> Response:
        response.headers[REQUEST_ID_HEADER] = g.get("request_id", "")
        duration_ms = round((time.perf_counter() - g.get("request_started_at", 0.0)) * 1000, 2)
        access_logger.info(
            "request completed",
            extra={
                "request_id": g.get("request_id"),
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify(
            error_body(error.code, error.message, current_request_id())
        ), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        code = _HTTP_ERROR_CODES.get(error.code or 500, "HTTP_ERROR")
        message = error.name if error.code else "Error HTTP"
        return jsonify(error_body(code, message, current_request_id())), error.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        error_logger.error(
            "unexpected error",
            extra={"request_id": current_request_id(), "exception_type": type(error).__name__},
            exc_info=error,
        )
        body = error_body("INTERNAL_ERROR", "Error interno del servidor", current_request_id())
        return jsonify(body), 500
