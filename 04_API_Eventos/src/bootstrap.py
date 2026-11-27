"""Composición del servicio Eventos: configuración, health, autorización y features.

Único punto donde se conectan implementaciones concretas con los casos de uso. Los repositorios
pueden inyectarse (pruebas sin base de datos); por defecto se construyen sobre PostgreSQL.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from eventpass_common.auth import JwtVerifier
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import create_database_engine, database_readiness
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from flask import Flask

from src.config import load_internal_service_token
from src.features.categories.handler import CategoryHandler, CategoryRepository
from src.features.categories.route import create_categories_blueprint
from src.features.events.handler import EventHandler, EventRepository
from src.features.events.route import create_events_blueprint
from src.features.stock.handler import StockHandler, StockUnitOfWork
from src.features.stock.route import create_stock_blueprint
from src.features.ticket_types.handler import TicketTypeHandler, TicketTypeRepository
from src.features.ticket_types.route import create_ticket_types_blueprint
from src.infrastructure.persistence.categories_repository import PostgresCategoryRepository
from src.infrastructure.persistence.database import Database
from src.infrastructure.persistence.events_repository import PostgresEventRepository
from src.infrastructure.persistence.stock_repository import PostgresStockUnitOfWork
from src.infrastructure.persistence.ticket_types_repository import PostgresTicketTypeRepository
from src.web.auth import Authenticator
from src.web.internal_auth import InternalServiceGuard

SERVICE_NAME = "eventos"
DEFAULT_PORT = 5002


@dataclass(frozen=True, slots=True)
class Repositories:
    """Puertos de persistencia que usan los casos de uso del servicio."""

    categories: CategoryRepository
    events: EventRepository
    ticket_types: TicketTypeRepository
    stock: StockUnitOfWork


def build_postgres_repositories(database: Database) -> Repositories:
    return Repositories(
        categories=PostgresCategoryRepository(database),
        events=PostgresEventRepository(database),
        ticket_types=PostgresTicketTypeRepository(database),
        stock=PostgresStockUnitOfWork(database),
    )


def create_app(
    settings: ServiceSettings | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repositories: Repositories | None = None,
) -> Flask:
    """Construye la aplicación; ``env`` (por defecto el del proceso) aporta el token interno."""
    source: Mapping[str, str] = os.environ if env is None else env
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=source)
    app = create_flask_app(resolved)
    app.register_blueprint(
        create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    )

    repos = repositories or build_postgres_repositories(_database_for(resolved))
    authenticator = Authenticator(_jwt_verifier(resolved))
    guard = InternalServiceGuard(load_internal_service_token(source))

    app.register_blueprint(
        create_categories_blueprint(CategoryHandler(repos.categories), authenticator)
    )
    app.register_blueprint(create_events_blueprint(EventHandler(repos.events), authenticator))
    app.register_blueprint(
        create_ticket_types_blueprint(TicketTypeHandler(repos.ticket_types), authenticator)
    )
    app.register_blueprint(create_stock_blueprint(StockHandler(repos.stock), guard))
    return app


def _database_for(settings: ServiceSettings) -> Database:
    if settings.database_url is None:
        return Database(None)
    return Database(create_database_engine(settings, settings.database_url))


def _jwt_verifier(settings: ServiceSettings) -> JwtVerifier | None:
    """Sin clave, emisor o audiencia no hay verificador: la API falla cerrada con 401."""
    if not (settings.jwt_public_key and settings.jwt_issuer and settings.jwt_audience):
        return None
    return JwtVerifier(settings.jwt_public_key, settings.jwt_issuer, settings.jwt_audience)
