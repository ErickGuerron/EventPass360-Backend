"""Puerto de persistencia de facturas; el adaptador PostgreSQL vive en infrastructure."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from eventpass_common.pagination import Page, PageRequest

from src.domain.billing.records import DocumentKind, InvoiceDocuments, InvoiceSummary, IssueOutcome
from src.domain.billing.snapshot import InvoiceSnapshot

DocumentBuilder = Callable[[str, datetime, InvoiceSnapshot], InvoiceDocuments]


class InvoiceRepository(Protocol):
    def issue(
        self,
        snapshot: InvoiceSnapshot,
        issued_at: datetime,
        build_documents: DocumentBuilder,
    ) -> IssueOutcome:
        """Recupera la factura de la compra o la crea de forma atómica con número nuevo."""
        ...

    def find_summary(self, invoice_id: int) -> InvoiceSummary | None: ...

    def find_document(self, invoice_id: int, kind: DocumentKind) -> bytes | None: ...

    def list_invoices(
        self,
        *,
        usuario_id: int | None,
        compra_id: int | None,
        page: PageRequest,
    ) -> Page[InvoiceSummary]: ...
