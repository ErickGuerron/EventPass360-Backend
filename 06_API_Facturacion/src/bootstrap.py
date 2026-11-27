"""Composición del servicio Facturación: configuración, health y dependencias propias."""

from __future__ import annotations

from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import database_readiness
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from flask import Flask

SERVICE_NAME = "facturacion"
DEFAULT_PORT = 5004


def create_app(settings: ServiceSettings | None = None) -> Flask:
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT)
    app = create_flask_app(resolved)
    health = create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    app.register_blueprint(health)
    return app
