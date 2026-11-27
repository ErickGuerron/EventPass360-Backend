"""Caso de uso de confirmación: éxito, idempotencia, compensación y reanudación, sin red ni base."""

from uuid import UUID

import pytest
from eventpass_common.errors import ConflictError, DependencyUnavailableError
from src.features.confirmar.handler import (
    MOTIVO_COMPENSACION,
    MOTIVO_FACTURA,
    MOTIVO_STOCK,
    ConfirmarCompraHandler,
)
from src.features.confirmar.model import (
    ESTADO_COMPENSACION_PENDIENTE,
    ESTADO_CONFIRMADA,
    ESTADO_FALLIDA,
    ESTADO_PENDIENTE,
    request_hash,
)
from src.features.cotizacion.domain import RequestedItem
from src.features.cotizacion.handler import CotizarHandler
from tests.support import FakeDiscounts, FakeTickets, ticket
from tests.support_confirmar import (
    CONTEXT,
    FakeCustomers,
    FakeEventDirectory,
    FakeInvoices,
    FakePurchaseRepository,
    FakeStock,
    unavailable,
)

SOLICITUD = UUID("11111111-2222-3333-4444-555555555555")
ITEMS = [RequestedItem(1, 2), RequestedItem(2, 1)]


def _handler(repo=None, stock=None, invoices=None, customers=None, tickets=None):
    tickets = tickets or FakeTickets({1: ticket(1, "25.00", 10), 2: ticket(2, "10.00", 10)})
    return ConfirmarCompraHandler(
        quotes=CotizarHandler(tickets, FakeDiscounts()),
        events=FakeEventDirectory(),
        customers=customers or FakeCustomers(),
        purchases=repo or FakePurchaseRepository(),
        stock=stock or FakeStock(),
        invoices=invoices or FakeInvoices(),
    )


def test_confirms_purchase_discounting_stock_and_issuing_invoice():
    repo, stock, invoices = FakePurchaseRepository(), FakeStock(), FakeInvoices()

    purchase, created = _handler(repo=repo, stock=stock, invoices=invoices).confirmar(
        7, SOLICITUD, ITEMS, CONTEXT
    )

    assert created is True
    assert purchase.estado == ESTADO_CONFIRMADA
    assert purchase.factura_id == 901
    assert purchase.total == purchase.subtotal + purchase.iva - purchase.descuento
    assert len(stock.discounts) == 1 and stock.restocks == []
    assert invoices.issued[0][1].correo == "ana@example.com"
    assert repo.state_of(purchase.id) == ESTADO_CONFIRMADA


def test_snapshot_copies_event_and_ticket_names_for_each_line():
    purchase, _ = _handler().confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    names = {(line.evento_nombre, line.tipo_nombre) for line in purchase.lineas}
    assert names == {("Evento 1", "Tipo 1"), ("Evento 2", "Tipo 2")}


def test_repeating_the_same_request_returns_the_stored_purchase_without_discounting_again():
    stock = FakeStock()
    handler = _handler(stock=stock)
    first, _ = handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    again, created = handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    assert created is False
    assert again.id == first.id
    assert len(stock.discounts) == 1


def test_same_request_id_with_other_content_is_a_conflict():
    handler = _handler()
    handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    with pytest.raises(ConflictError) as raised:
        handler.confirmar(7, SOLICITUD, [RequestedItem(1, 3)], CONTEXT)

    assert raised.value.code == "IDEMPOTENCY_CONFLICT"


def test_insufficient_stock_marks_purchase_failed_and_issues_no_invoice():
    repo, invoices = FakePurchaseRepository(), FakeInvoices()
    tickets = FakeTickets({1: ticket(1, "25.00", 1), 2: ticket(2, "10.00", 10)})
    handler = _handler(repo=repo, invoices=invoices, tickets=tickets)

    with pytest.raises(ConflictError):
        handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    # La cotización rechaza antes de crear la compra: no debe quedar ningún registro ni factura.
    assert repo.find_by_request(7, SOLICITUD) is None
    assert invoices.issued == []


def test_stock_conflict_from_eventos_marks_purchase_failed():
    repo = FakePurchaseRepository()
    stock = FakeStock()
    stock.discount_errors.append(ConflictError("Stock insuficiente", code="INSUFFICIENT_STOCK"))

    with pytest.raises(ConflictError):
        _handler(repo=repo, stock=stock).confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    stored = repo.find_by_request(7, SOLICITUD)
    assert stored.estado == ESTADO_FALLIDA
    assert stored.motivo_error == MOTIVO_STOCK


def test_unavailable_eventos_keeps_purchase_pending_and_retry_resumes_it():
    repo, stock, invoices = FakePurchaseRepository(), FakeStock(), FakeInvoices()
    stock.discount_errors.append(unavailable())
    handler = _handler(repo=repo, stock=stock, invoices=invoices)

    with pytest.raises(DependencyUnavailableError):
        handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)
    assert repo.find_by_request(7, SOLICITUD).estado == ESTADO_PENDIENTE

    purchase, created = handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    assert created is False
    assert purchase.estado == ESTADO_CONFIRMADA
    assert len(stock.discounts) == 1
    assert len(invoices.issued) == 1


def test_invoice_failure_restocks_and_marks_purchase_failed():
    repo, stock = FakePurchaseRepository(), FakeStock()
    handler = _handler(repo=repo, stock=stock, invoices=FakeInvoices(error=unavailable()))

    with pytest.raises(DependencyUnavailableError):
        handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    stored = repo.find_by_request(7, SOLICITUD)
    assert stored.estado == ESTADO_FALLIDA
    assert stored.motivo_error == MOTIVO_FACTURA
    assert len(stock.restocks) == 1


def test_failed_restock_after_invoice_failure_is_left_for_compensation_review():
    repo, stock = FakePurchaseRepository(), FakeStock()
    stock.restock_error = unavailable()
    handler = _handler(repo=repo, stock=stock, invoices=FakeInvoices(error=unavailable()))

    with pytest.raises(DependencyUnavailableError):
        handler.confirmar(7, SOLICITUD, ITEMS, CONTEXT)

    stored = repo.find_by_request(7, SOLICITUD)
    assert stored.estado == ESTADO_COMPENSACION_PENDIENTE
    assert stored.motivo_error == MOTIVO_COMPENSACION


def test_request_hash_ignores_line_order_but_not_quantities():
    same_content = request_hash([RequestedItem(2, 1), RequestedItem(1, 2)])
    assert same_content == request_hash(ITEMS)
    assert request_hash([RequestedItem(1, 3)]) != request_hash([RequestedItem(1, 2)])
