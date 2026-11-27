"""Composición del servicio Compras: configuración, health, clientes HTTP y casos de uso.

Las dependencias externas se inyectan explícitamente. Los parámetros ``events``, ``promotions``
y ``verify_token`` permiten sustituir adaptadores en pruebas sin tocar la composición real.
"""

from __future__ import annotations

import os

import httpx
from eventpass_common.auth import JwtVerifier, Principal
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import database_readiness
from eventpass_common.errors import UnauthorizedError
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from eventpass_common.http_client import DEFAULT_TIMEOUT
from flask import Flask

from src.features.cotizacion.handler import CotizarHandler
from src.features.cotizacion.ports import DiscountProvider, TicketCatalog
from src.features.cotizacion.route import TokenVerifier, create_cotizacion_blueprint
from src.infrastructure.clients.events_client import EventsClient
from src.infrastructure.clients.promotions_client import PromotionsClient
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
) -> Flask:
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT)
    app = create_flask_app(resolved)
    health = create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    app.register_blueprint(health)

    resolved_upstreams = upstreams or load_upstream_settings(os.environ)
    handler = CotizarHandler(
        tickets=events or _build_events_client(resolved_upstreams),
        discounts=promotions or _build_promotions_client(resolved_upstreams),
    )
    verifier = verify_token or _build_token_verifier(resolved)
    app.register_blueprint(create_cotizacion_blueprint(verifier, handler))
    return app


def _build_events_client(upstreams: UpstreamSettings) -> EventsClient:
    return EventsClient(upstreams.events_url, httpx.Client(timeout=DEFAULT_TIMEOUT))


def _build_promotions_client(upstreams: UpstreamSettings) -> PromotionsClient:
    return PromotionsClient(
        upstreams.promotions_url,
        upstreams.internal_service_token,
        httpx.Client(timeout=DEFAULT_TIMEOUT),
    )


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
