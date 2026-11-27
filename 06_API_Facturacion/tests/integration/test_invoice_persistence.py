"""Persistencia de facturas en PostgreSQL: emisión, idempotencia, numeración y descarga."""

import re

import pytest
from eventpass_common.auth import Principal
from eventpass_common.errors import NotFoundError
from sqlalchemy import text
from src.features.download_invoice.handler import DownloadInvoiceHandler
from src.infrastructure.documents.builder import build_invoice_documents
from src.infrastructure.persistence.invoice_repository import SqlInvoiceRepository
from tests.factories import ISSUED_AT, snapshot

pytestmark = pytest.mark.integration

NUMERO_PATTERN = re.compile(r"FAC-\d{9}")


def _invoice_rows(engine, compra_id):
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT id, numero, xml, pdf FROM eventpass.facturas WHERE compra_id = :c"),
            {"c": compra_id},
        ).all()


def test_emission_persists_one_invoice_with_fac_number(engine, create_purchase):
    compra_id, usuario_id = create_purchase()
    repository = SqlInvoiceRepository(engine)

    outcome = repository.issue(
        snapshot(compra_id=compra_id, usuario_id=usuario_id), ISSUED_AT, build_invoice_documents
    )

    rows = _invoice_rows(engine, compra_id)
    assert outcome.created is True
    assert NUMERO_PATTERN.fullmatch(outcome.summary.numero)
    assert len(rows) == 1
    assert rows[0].numero == outcome.summary.numero
    assert bytes(rows[0].xml).startswith(b"<?xml")
    assert bytes(rows[0].pdf).startswith(b"%PDF-")


def test_retry_returns_same_invoice_without_duplicate_row(engine, create_purchase):
    compra_id, usuario_id = create_purchase()
    repository = SqlInvoiceRepository(engine)
    payload = snapshot(compra_id=compra_id, usuario_id=usuario_id)

    first = repository.issue(payload, ISSUED_AT, build_invoice_documents)
    second = repository.issue(payload, ISSUED_AT, build_invoice_documents)

    assert second.created is False
    assert second.summary.id == first.summary.id
    assert second.summary.numero == first.summary.numero
    assert len(_invoice_rows(engine, compra_id)) == 1


def test_numbers_are_unique_across_distinct_invoices(engine, create_purchase):
    repository = SqlInvoiceRepository(engine)
    numbers = []
    for _ in range(2):
        compra_id, usuario_id = create_purchase()
        outcome = repository.issue(
            snapshot(compra_id=compra_id, usuario_id=usuario_id),
            ISSUED_AT,
            build_invoice_documents,
        )
        numbers.append(outcome.summary.numero)

    assert numbers[0] != numbers[1]


def test_downloaded_documents_are_the_persisted_emitted_bytes(engine, create_purchase):
    compra_id, usuario_id = create_purchase()
    repository = SqlInvoiceRepository(engine)
    emitted = {}

    def capture(numero, fecha, snap):
        emitted["docs"] = build_invoice_documents(numero, fecha, snap)
        return emitted["docs"]

    outcome = repository.issue(
        snapshot(compra_id=compra_id, usuario_id=usuario_id), ISSUED_AT, capture
    )

    assert repository.find_document(outcome.summary.id, "xml") == emitted["docs"].xml
    assert repository.find_document(outcome.summary.id, "pdf") == emitted["docs"].pdf


def test_other_client_receives_not_found(engine, create_purchase):
    compra_id, usuario_id = create_purchase()
    _, other_user_id = create_purchase()
    repository = SqlInvoiceRepository(engine)
    outcome = repository.issue(
        snapshot(compra_id=compra_id, usuario_id=usuario_id), ISSUED_AT, build_invoice_documents
    )

    with pytest.raises(NotFoundError):
        DownloadInvoiceHandler(repository).execute(
            outcome.summary.id, Principal(user_id=other_user_id, role="CLIENTE"), "xml"
        )
