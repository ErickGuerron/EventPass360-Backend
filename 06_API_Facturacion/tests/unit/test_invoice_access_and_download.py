"""Autorización de lectura de facturas (propietario, ADMIN, ocultamiento 404) y nombre seguro."""

from datetime import datetime, timezone

import pytest
from eventpass_common.auth import Principal
from eventpass_common.errors import NotFoundError
from eventpass_common.pagination import PageRequest
from src.domain.billing.access import can_read_invoice
from src.domain.billing.records import InvoiceSummary
from src.features.download_invoice.handler import DownloadInvoiceHandler, build_download_filename
from src.features.list_invoices.handler import ListInvoicesHandler
from src.infrastructure.documents.builder import build_invoice_documents
from tests.factories import ISSUED_AT, snapshot
from tests.fakes import FakeInvoiceRepository

SUMMARY = InvoiceSummary(
    id=1,
    compra_id=1001,
    usuario_id=7,
    numero="FAC-000000001",
    fecha=datetime(2026, 11, 27, tzinfo=timezone.utc),
    estado="EMITIDA",
)


def test_owner_and_admin_can_read_and_other_clients_cannot():
    assert can_read_invoice(SUMMARY, user_id=7, is_admin=False) is True
    assert can_read_invoice(SUMMARY, user_id=8, is_admin=False) is False
    assert can_read_invoice(SUMMARY, user_id=8, is_admin=True) is True


@pytest.mark.parametrize(
    ("numero", "extension", "expected"),
    [
        ("FAC-000000001", "pdf", "FAC-000000001.pdf"),
        ("FAC-../../x", "xml", "FAC-x.xml"),
        ("FAC 1;rm", "xml", "FAC1rm.xml"),
        ("", "pdf", "factura.pdf"),
    ],
)
def test_download_filename_keeps_only_safe_characters(numero, extension, expected):
    assert build_download_filename(numero, extension) == expected


def _repository_with_invoice():
    repository = FakeInvoiceRepository()
    outcome = repository_issue(repository)
    return repository, outcome.summary.id


def repository_issue(repository):
    return repository.issue(snapshot(), ISSUED_AT, lambda n, f, s: build_invoice_documents(n, f, s))


def test_other_client_gets_not_found_for_either_format():
    repository, invoice_id = _repository_with_invoice()
    handler = DownloadInvoiceHandler(repository)

    for kind in ("xml", "pdf"):
        with pytest.raises(NotFoundError):
            handler.execute(invoice_id, Principal(user_id=8, role="CLIENTE"), kind)


def test_missing_invoice_is_not_found():
    handler = DownloadInvoiceHandler(FakeInvoiceRepository())

    with pytest.raises(NotFoundError):
        handler.execute(999, Principal(user_id=7, role="ADMIN"), "pdf")


def test_owner_downloads_xml_with_mime_and_safe_name():
    repository, invoice_id = _repository_with_invoice()

    result = DownloadInvoiceHandler(repository).execute(
        invoice_id, Principal(user_id=7, role="CLIENTE"), "xml"
    )

    assert result.content_type == "application/xml"
    assert result.filename == "FAC-000000001.xml"
    assert result.content.startswith(b"<?xml")


def test_admin_downloads_pdf_of_any_client():
    repository, invoice_id = _repository_with_invoice()

    result = DownloadInvoiceHandler(repository).execute(
        invoice_id, Principal(user_id=1, role="ADMIN"), "pdf"
    )

    assert result.content_type == "application/pdf"
    assert result.content.startswith(b"%PDF-")


def test_client_list_contains_only_own_invoices_and_admin_sees_all():
    repository = FakeInvoiceRepository()
    builder = lambda n, f, s: build_invoice_documents(n, f, s)  # noqa: E731
    repository.issue(snapshot(compra_id=1, usuario_id=7), ISSUED_AT, builder)
    repository.issue(snapshot(compra_id=2, usuario_id=8), ISSUED_AT, builder)
    handler = ListInvoicesHandler(repository)

    page = PageRequest(page=1, page_size=20)

    client_page = handler.execute(Principal(user_id=7, role="CLIENTE"), None, page)
    admin_page = handler.execute(Principal(user_id=1, role="ADMIN"), None, page)

    assert [item.usuario_id for item in client_page.items] == [7]
    assert admin_page.total == 2
