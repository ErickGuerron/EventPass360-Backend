"""Caso de uso: listar facturas visibles para el llamante (propias o todas si es ADMIN)."""

from __future__ import annotations

from eventpass_common.auth import Principal
from eventpass_common.pagination import Page, PageRequest
from src.domain.billing.access import is_administrator
from src.domain.billing.records import InvoiceSummary
from src.domain.billing.repository import InvoiceRepository


class ListInvoicesHandler:
    def __init__(self, repository: InvoiceRepository) -> None:
        self._repository = repository

    def execute(
        self,
        principal: Principal,
        compra_id: int | None,
        page: PageRequest,
    ) -> Page[InvoiceSummary]:
        scope = None if is_administrator(principal.role) else principal.user_id
        return self._repository.list_invoices(usuario_id=scope, compra_id=compra_id, page=page)
