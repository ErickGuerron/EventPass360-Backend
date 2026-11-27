"""Composición del servicio Usuarios: configuración, health, dependencias propias y blueprints."""

from __future__ import annotations

import os
from collections.abc import Mapping

from eventpass_common.config import ConfigurationError, ServiceSettings, load_service_settings
from eventpass_common.db import create_database_engine, database_readiness
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from eventpass_common.internal_auth import InternalServiceGuard
from flask import Flask

from src.features.customer_lookup.handler import CustomerLookupHandler
from src.features.customer_lookup.route import create_customer_lookup_blueprint
from src.features.login.handler import LoginHandler
from src.features.login.route import create_login_blueprint
from src.features.registro.handler import RegisterClientHandler
from src.features.registro.route import create_registro_blueprint
from src.infrastructure.persistence.user_repository import (
    SqlAlchemyUserRepository,
    UnavailableUserRepository,
)
from src.infrastructure.security.jwt_private_key import load_jwt_private_key
from src.infrastructure.security.password_hasher import Argon2PasswordHasher
from src.infrastructure.security.token_issuer import Es256TokenIssuer, UnavailableTokenIssuer
from src.ports import TokenIssuer, UserRepository

SERVICE_NAME = "usuarios"
DEFAULT_PORT = 5001


def create_app(
    settings: ServiceSettings | None = None,
    *,
    user_repository: UserRepository | None = None,
    token_issuer: TokenIssuer | None = None,
    internal_service_token: str | None = None,
) -> Flask:
    """Compone la aplicación. Sin repositorio o emisor explícitos usa los de la configuración.

    Sin DATABASE_URL o sin clave de firma, los endpoints afectados responden 503 controlado.
    """
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT)
    app = create_flask_app(resolved)
    repository = user_repository if user_repository is not None else _default_repository(resolved)
    issuer = token_issuer if token_issuer is not None else UnavailableTokenIssuer()
    hasher = Argon2PasswordHasher()

    app.register_blueprint(
        create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    )
    app.register_blueprint(create_registro_blueprint(RegisterClientHandler(repository, hasher)))
    app.register_blueprint(create_login_blueprint(LoginHandler(repository, hasher, issuer)))
    guard = InternalServiceGuard(_internal_token(internal_service_token))
    app.register_blueprint(
        create_customer_lookup_blueprint(CustomerLookupHandler(repository), guard)
    )
    return app


def _internal_token(explicit: str | None) -> str | None:
    if explicit is not None:
        return explicit.strip() or None
    return (os.environ.get("INTERNAL_SERVICE_TOKEN") or "").strip() or None


def create_production_app(env: Mapping[str, str] | None = None) -> Flask:
    """Arranque de producción: falla cerrado si falta la clave o el emisor/audiencia."""
    source = os.environ if env is None else env
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, source)
    private_key = load_jwt_private_key(source)
    if settings.jwt_issuer is None:
        raise ConfigurationError("JWT_ISSUER es obligatoria para emitir tokens")
    if settings.jwt_audience is None:
        raise ConfigurationError("JWT_AUDIENCE es obligatoria para emitir tokens")
    issuer = Es256TokenIssuer(
        private_key,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    return create_app(settings, token_issuer=issuer)


def _default_repository(settings: ServiceSettings) -> UserRepository:
    if settings.database_url is None:
        return UnavailableUserRepository()
    return SqlAlchemyUserRepository(create_database_engine(settings, settings.database_url))
