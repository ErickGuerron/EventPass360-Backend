"""Composición del servicio Facturación: configuración, health, repositorio y rutas propias."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from datetime import datetime, timezone

from eventpass_common.auth import JwtVerifier
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.db import create_database_engine, database_readiness
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from flask import Flask

from src.domain.billing.repository import InvoiceRepository
from src.features.download_invoice.handler import DownloadInvoiceHandler
from src.features.download_invoice.route import create_download_invoice_blueprint
from src.features.issue_invoice.handler import IssueInvoiceHandler
from src.features.issue_invoice.route import create_issue_invoice_blueprint
from src.features.list_invoices.handler import ListInvoicesHandler
from src.features.list_invoices.route import create_list_invoices_blueprint
from src.infrastructure.documents.builder import build_invoice_documents
from src.infrastructure.persistence.invoice_repository import SqlInvoiceRepository
from src.infrastructure.persistence.unavailable_repository import UnavailableInvoiceRepository

SERVICE_NAME = "facturacion"
DEFAULT_PORT = 5004
INTERNAL_TOKEN_VARIABLE = "INTERNAL_SERVICE_TOKEN"


def create_app(
    settings: ServiceSettings | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repository: InvoiceRepository | None = None,
    clock: Callable[[], datetime] | None = None,
) -> Flask:
    source = os.environ if env is None else env
    resolved = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=source)
    app = create_flask_app(resolved)
    app.register_blueprint(
        create_health_blueprint(SERVICE_NAME, {"database": database_readiness(resolved)})
    )

    invoices = repository or _default_repository(resolved)
    verifier = _jwt_verifier(resolved)
    issue_handler = IssueInvoiceHandler(
        invoices,
        clock=clock or _utc_now,
        build_documents=build_invoice_documents,
    )
    app.register_blueprint(
        create_issue_invoice_blueprint(
            issue_handler, _read_optional(source, INTERNAL_TOKEN_VARIABLE)
        )
    )
    app.register_blueprint(create_list_invoices_blueprint(ListInvoicesHandler(invoices), verifier))
    app.register_blueprint(
        create_download_invoice_blueprint(DownloadInvoiceHandler(invoices), verifier)
    )
    return app


def _default_repository(settings: ServiceSettings) -> InvoiceRepository:
    if settings.database_url is None:
        return UnavailableInvoiceRepository()
    return SqlInvoiceRepository(create_database_engine(settings, settings.database_url))


def _jwt_verifier(settings: ServiceSettings) -> JwtVerifier | None:
    if not (settings.jwt_public_key and settings.jwt_issuer and settings.jwt_audience):
        return None
    return JwtVerifier(settings.jwt_public_key, settings.jwt_issuer, settings.jwt_audience)


def _read_optional(source: Mapping[str, str], key: str) -> str | None:
    return source.get(key, "").strip() or None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)
