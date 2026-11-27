"""Registros de facturación sin dependencias de transporte ni de persistencia."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

DocumentKind = Literal["xml", "pdf"]


@dataclass(frozen=True, slots=True)
class InvoiceSummary:
    """Metadatos de una factura; nunca incluye los bytes de los documentos."""

    id: int
    compra_id: int
    usuario_id: int
    numero: str
    fecha: datetime
    estado: str


@dataclass(frozen=True, slots=True)
class InvoiceDocuments:
    xml: bytes
    pdf: bytes


@dataclass(frozen=True, slots=True)
class IssueOutcome:
    summary: InvoiceSummary
    created: bool
