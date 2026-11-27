"""Construcción de ambos documentos desde un único snapshot (RN-11, CP-15)."""

from __future__ import annotations

from datetime import datetime

from src.domain.billing.records import InvoiceDocuments
from src.domain.billing.snapshot import InvoiceSnapshot
from src.infrastructure.documents.pdf_document import render_invoice_pdf
from src.infrastructure.documents.xml_document import render_invoice_xml


def build_invoice_documents(
    numero: str, fecha: datetime, snapshot: InvoiceSnapshot
) -> InvoiceDocuments:
    return InvoiceDocuments(
        xml=render_invoice_xml(numero, fecha, snapshot),
        pdf=render_invoice_pdf(numero, fecha, snapshot),
    )
