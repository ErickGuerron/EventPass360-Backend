"""Caso de uso de emisión: validación previa, idempotencia por compra_id y numeración."""

import pytest
from eventpass_common.errors import BadRequestError
from src.features.issue_invoice.handler import IssueInvoiceHandler
from src.infrastructure.documents.builder import build_invoice_documents
from tests.factories import ISSUED_AT, snapshot
from tests.fakes import FakeInvoiceRepository


def _handler(repository, builds=None):
    def build(numero, fecha, snap):
        if builds is not None:
            builds.append(numero)
        return build_invoice_documents(numero, fecha, snap)

    return IssueInvoiceHandler(repository, clock=lambda: ISSUED_AT, build_documents=build)


def test_inconsistent_totals_are_rejected_before_touching_storage():
    repository = FakeInvoiceRepository()

    with pytest.raises(BadRequestError):
        _handler(repository).execute(snapshot(total="81.95"))

    assert repository.issue_calls == 0
    assert repository.invoices == {}


def test_retry_returns_existing_invoice_without_renumbering_or_rebuilding():
    repository = FakeInvoiceRepository()
    builds: list[str] = []
    handler = _handler(repository, builds)

    first = handler.execute(snapshot())
    second = handler.execute(snapshot())

    assert first.created is True
    assert second.created is False
    assert first.summary.id == second.summary.id
    assert first.summary.numero == second.summary.numero == "FAC-000000001"
    assert builds == ["FAC-000000001"]
    assert len(repository.invoices) == 1


def test_distinct_purchases_receive_distinct_numbers():
    repository = FakeInvoiceRepository()
    handler = _handler(repository)

    first = handler.execute(snapshot(compra_id=1))
    second = handler.execute(snapshot(compra_id=2))

    assert first.summary.numero != second.summary.numero
