"""Caso de uso: descargar XML o PDF. Propietario o ADMIN; si no, 404 que oculta existencia."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eventpass_common.auth import Principal
from eventpass_common.errors import NotFoundError
from src.domain.billing.access import can_read_invoice, is_administrator
from src.domain.billing.records import DocumentKind
from src.domain.billing.repository import InvoiceRepository

_CONTENT_TYPES: dict[str, str] = {"xml": "application/xml", "pdf": "application/pdf"}
_UNSAFE_FILENAME_CHARACTERS = re.compile(r"[^A-Za-z0-9_-]")


@dataclass(frozen=True, slots=True)
class DownloadedDocument:
    filename: str
    content_type: str
    content: bytes


def build_download_filename(numero: str, extension: str) -> str:
    """Conserva solo [A-Za-z0-9_-]: evita inyección en Content-Disposition."""
    safe_stem = _UNSAFE_FILENAME_CHARACTERS.sub("", numero) or "factura"
    return f"{safe_stem}.{extension}"


class DownloadInvoiceHandler:
    def __init__(self, repository: InvoiceRepository) -> None:
        self._repository = repository

    def execute(
        self,
        invoice_id: int,
        principal: Principal,
        kind: DocumentKind,
    ) -> DownloadedDocument:
        summary = self._repository.find_summary(invoice_id)
        if summary is None or not can_read_invoice(
            summary,
            user_id=principal.user_id,
            is_admin=is_administrator(principal.role),
        ):
            raise NotFoundError()
        content = self._repository.find_document(invoice_id, kind)
        if content is None:
            raise NotFoundError()
        return DownloadedDocument(
            filename=build_download_filename(summary.numero, kind),
            content_type=_CONTENT_TYPES[kind],
            content=content,
        )
