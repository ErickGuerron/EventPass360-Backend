"""Composición del servicio Promociones: configuración, health, persistencia y rutas."""

from __future__ import annotations

import os
from collections.abc import Mapping

from eventpass_common.auth import JwtVerifier
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import create_database_engine, database_readiness
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from flask import Flask

from src.dependencies import PromocionesDependencias
from src.domain.promocion_repositorio import PromocionesRepositorio
from src.features.actualizar_promocion.route import register as registrar_actualizacion
from src.features.calcular_promocion.route import register as registrar_calculo
from src.features.consultar_promociones.route import register as registrar_consulta
from src.features.crear_promocion.route import register as registrar_creacion
from src.features.desactivar_promocion.route import register as registrar_baja
from src.infrastructure.persistence.promociones_repository import PromocionesRepositorioSql

SERVICE_NAME = "promociones"
DEFAULT_PORT = 5003
INTERNAL_TOKEN_KEY = "INTERNAL_SERVICE_TOKEN"


def create_app(
    settings: ServiceSettings | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repository: PromocionesRepositorio | None = None,
) -> Flask:
    """Compone la aplicación. ``env`` aporta solo INTERNAL_SERVICE_TOKEN; None lee el entorno."""
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=env)
    app = create_flask_app(resolved)
    health = create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    app.register_blueprint(health)

    deps = PromocionesDependencias(
        repositorio=repository or PromocionesRepositorioSql(_motor(resolved)),
        verificador=_verificador(resolved),
        token_interno=_token_interno(env),
    )
    registrar_consulta(app, deps)
    registrar_creacion(app, deps)
    registrar_actualizacion(app, deps)
    registrar_baja(app, deps)
    registrar_calculo(app, deps)
    return app


def _motor(settings: ServiceSettings):
    if settings.database_url is None:
        return None
    return create_database_engine(settings, settings.database_url)


def _verificador(settings: ServiceSettings) -> JwtVerifier | None:
    """Sin configuración JWT completa no hay verificador: las rutas protegidas cierran con 401."""
    if not (settings.jwt_public_key and settings.jwt_issuer and settings.jwt_audience):
        return None
    return JwtVerifier(settings.jwt_public_key, settings.jwt_issuer, settings.jwt_audience)


def _token_interno(env: Mapping[str, str] | None) -> str | None:
    source = os.environ if env is None else env
    return source.get(INTERNAL_TOKEN_KEY, "").strip() or None
