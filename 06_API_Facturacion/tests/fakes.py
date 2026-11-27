"""Repositorio en memoria que cumple el puerto InvoiceRepository (solo pruebas unitarias)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from eventpass_common.pagination import Page, PageRequest
from src.domain.billing.numbering import format_invoice_number
from src.domain.billing.records import DocumentKind, InvoiceDocuments, InvoiceSummary, IssueOutcome
from src.domain.billing.repository import DocumentBuilder
from src.domain.billing.snapshot import InvoiceSnapshot


@dataclass
class _StoredInvoice:
    summary: InvoiceSummary
    documents: InvoiceDocuments


class FakeInvoiceRepository:
    def __init__(self) -> None:
        self.invoices: dict[int, _StoredInvoice] = {}
        self.issue_calls = 0
        self._next_id = 1
        self._next_sequence = 1

    def issue(
        self,
        snapshot: InvoiceSnapshot,
        issued_at: datetime,
        build_documents: DocumentBuilder,
    ) -> IssueOutcome:
        self.issue_calls += 1
        for stored in self.invoices.values():
            if stored.summary.compra_id == snapshot.compra_id:
                return IssueOutcome(summary=stored.summary, created=False)
        numero = format_invoice_number(self._next_sequence)
        self._next_sequence += 1
        documents = build_documents(numero, issued_at, snapshot)
        summary = InvoiceSummary(
            id=self._next_id,
            compra_id=snapshot.compra_id,
            usuario_id=snapshot.usuario_id,
            numero=numero,
            fecha=issued_at,
            estado="EMITIDA",
        )
        self._next_id += 1
        self.invoices[summary.id] = _StoredInvoice(summary, documents)
        return IssueOutcome(summary=summary, created=True)

    def find_summary(self, invoice_id: int) -> InvoiceSummary | None:
        stored = self.invoices.get(invoice_id)
        return stored.summary if stored else None

    def find_document(self, invoice_id: int, kind: DocumentKind) -> bytes | None:
        stored = self.invoices.get(invoice_id)
        if stored is None:
            return None
        return stored.documents.xml if kind == "xml" else stored.documents.pdf

    def list_invoices(
        self,
        *,
        usuario_id: int | None,
        compra_id: int | None,
        page: PageRequest,
    ) -> Page[InvoiceSummary]:
        matching = [
            stored.summary
            for stored in sorted(self.invoices.values(), key=lambda s: s.summary.id, reverse=True)
            if (usuario_id is None or stored.summary.usuario_id == usuario_id)
            and (compra_id is None or stored.summary.compra_id == compra_id)
        ]
        items = matching[page.offset : page.offset + page.page_size]
        return Page(items=items, total=len(matching), page=page.page, page_size=page.page_size)
