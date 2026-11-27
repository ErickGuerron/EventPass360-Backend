"""Caso de uso: emitir o recuperar la factura de una compra (sin Flask ni SQL)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from src.domain.billing.records import IssueOutcome
from src.domain.billing.repository import DocumentBuilder, InvoiceRepository
from src.domain.billing.snapshot import InvoiceSnapshot, validate_snapshot_totals

logger = logging.getLogger("eventpass.facturacion")


class IssueInvoiceHandler:
    def __init__(
        self,
        repository: InvoiceRepository,
        *,
        clock: Callable[[], datetime],
        build_documents: DocumentBuilder,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._build_documents = build_documents

    def execute(self, snapshot: InvoiceSnapshot) -> IssueOutcome:
        validate_snapshot_totals(snapshot)
        outcome = self._repository.issue(snapshot, self._clock(), self._build_documents)
        logger.info(
            "factura emitida" if outcome.created else "factura existente recuperada",
            extra={
                "compra_id": snapshot.compra_id,
                "factura_id": outcome.summary.id,
                "numero": outcome.summary.numero,
            },
        )
        return outcome
