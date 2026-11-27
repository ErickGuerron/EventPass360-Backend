"""Composición de Compras: configuración, health, clientes HTTP, base propia y casos de uso.

Las dependencias externas se inyectan explícitamente. Los parámetros permiten sustituir adaptadores
en pruebas sin tocar la composición real.
"""

from __future__ import annotations

import os

import httpx
from eventpass_common.auth import JwtVerifier, Principal
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import create_database_engine
from eventpass_common.errors import UnauthorizedError
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from eventpass_common.http_client import DEFAULT_TIMEOUT
from flask import Flask

from src.features.confirmar.handler import ConfirmarCompraHandler
from src.features.confirmar.ports import (
    CustomerDirectory,
    EventDirectory,
    InvoicePort,
    PurchaseRepository,
    StockPort,
)
from src.features.confirmar.route import create_confirmar_blueprint
from src.features.cotizacion.handler import CotizarHandler
from src.features.cotizacion.ports import DiscountProvider, TicketCatalog
from src.features.cotizacion.route import TokenVerifier, create_cotizacion_blueprint
from src.infrastructure.clients.event_directory_client import EventDirectoryClient
from src.infrastructure.clients.events_client import EventsClient
from src.infrastructure.clients.invoice_client import InvoiceClient
from src.infrastructure.clients.promotions_client import PromotionsClient
from src.infrastructure.clients.stock_client import StockClient
from src.infrastructure.clients.users_client import UsersClient
from src.infrastructure.persistence.purchase_repository import (
    SqlAlchemyPurchaseRepository,
    UnavailableCompraRepository,
)
from src.settings import UpstreamSettings, load_upstream_settings

SERVICE_NAME = "compras"
DEFAULT_PORT = 5000


def create_app(
    settings: ServiceSettings | None = None,
    upstreams: UpstreamSettings | None = None,
    *,
    events: TicketCatalog | None = None,
    promotions: DiscountProvider | None = None,
    verify_token: TokenVerifier | None = None,
    purchases: PurchaseRepository | None = None,
    event_directory: EventDirectory | None = None,
    customers: CustomerDirectory | None = None,
    stock: StockPort | None = None,
    invoices: InvoicePort | None = None,
) -> Flask:
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT)
    app = create_flask_app(resolved)
    health = create_health_blueprint(SERVICE_NAME)
    app.register_blueprint(health)

    resolved_upstreams = upstreams or load_upstream_settings(os.environ)
    quotes = CotizarHandler(
        tickets=events or _build_events_client(resolved_upstreams),
        discounts=promotions or _build_promotions_client(resolved_upstreams),
    )
    verifier = verify_token or _build_token_verifier(resolved)
    app.register_blueprint(create_cotizacion_blueprint(verifier, quotes))

    repository = purchases or _default_purchase_repository(resolved)
    confirmar = ConfirmarCompraHandler(
        quotes=quotes,
        events=event_directory
        or EventDirectoryClient(
            resolved_upstreams.events_url, httpx.Client(timeout=DEFAULT_TIMEOUT)
        ),
        customers=customers
        or UsersClient(
            resolved_upstreams.users_url,
            resolved_upstreams.internal_service_token,
            httpx.Client(timeout=DEFAULT_TIMEOUT),
        ),
        purchases=repository,
        stock=stock
        or StockClient(
            resolved_upstreams.events_url,
            resolved_upstreams.internal_service_token,
            httpx.Client(timeout=DEFAULT_TIMEOUT),
        ),
        invoices=invoices
        or InvoiceClient(
            resolved_upstreams.invoices_url,
            resolved_upstreams.internal_service_token,
            httpx.Client(timeout=DEFAULT_TIMEOUT),
        ),
    )
    app.register_blueprint(create_confirmar_blueprint(verifier, confirmar, repository))
    return app


def _build_events_client(upstreams: UpstreamSettings) -> EventsClient:
    return EventsClient(upstreams.events_url, httpx.Client(timeout=DEFAULT_TIMEOUT))


def _build_promotions_client(upstreams: UpstreamSettings) -> PromotionsClient:
    return PromotionsClient(
        upstreams.promotions_url,
        upstreams.internal_service_token,
        httpx.Client(timeout=DEFAULT_TIMEOUT),
    )


def _default_purchase_repository(settings: ServiceSettings) -> PurchaseRepository:
    if settings.database_url is None:
        return UnavailableCompraRepository()
    return SqlAlchemyPurchaseRepository(create_database_engine(settings, settings.database_url))


def _build_token_verifier(settings: ServiceSettings) -> TokenVerifier:
    """Sin claves JWT configuradas se rechaza todo token (fallo cerrado)."""
    if settings.jwt_public_key and settings.jwt_issuer and settings.jwt_audience:
        return JwtVerifier(
            settings.jwt_public_key,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
        ).verify
    return _reject_all_tokens


def _reject_all_tokens(_token: str) -> Principal:
    raise UnauthorizedError()
