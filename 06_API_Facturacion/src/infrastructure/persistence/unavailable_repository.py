"""Repositorio de reemplazo cuando no hay DATABASE_URL: falla cerrado con 503 en cada operación."""

from __future__ import annotations

from datetime import datetime

from eventpass_common.errors import DependencyUnavailableError
from eventpass_common.pagination import Page, PageRequest
from src.domain.billing.records import DocumentKind, InvoiceSummary, IssueOutcome
from src.domain.billing.repository import DocumentBuilder
from src.domain.billing.snapshot import InvoiceSnapshot


class UnavailableInvoiceRepository:
    def issue(
        self,
        snapshot: InvoiceSnapshot,
        issued_at: datetime,
        build_documents: DocumentBuilder,
    ) -> IssueOutcome:
        raise DependencyUnavailableError()

    def find_summary(self, invoice_id: int) -> InvoiceSummary | None:
        raise DependencyUnavailableError()

    def find_document(self, invoice_id: int, kind: DocumentKind) -> bytes | None:
        raise DependencyUnavailableError()

    def list_invoices(
        self,
        *,
        usuario_id: int | None,
        compra_id: int | None,
        page: PageRequest,
    ) -> Page[InvoiceSummary]:
        raise DependencyUnavailableError()
