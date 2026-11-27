"""Concurrencia de emisión de facturas contra PostgreSQL real.

Varios hilos emiten la factura de la MISMA compra a la vez: debe existir exactamente una fila y
todos deben devolver el mismo número. Otra prueba emite facturas de compras distintas en paralelo:
los números deben ser únicos. Los hilos parten en simultáneo mediante una barrera.
"""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text
from src.infrastructure.documents.builder import build_invoice_documents
from src.infrastructure.persistence.invoice_repository import SqlInvoiceRepository
from tests.factories import ISSUED_AT, snapshot

pytestmark = pytest.mark.integration

HILOS = 8


@pytest.fixture
def service_engine(database_url):
    """Motor con el rol de servicio y pool suficiente para que los hilos compitan de verdad."""
    engine = create_engine(database_url, pool_size=HILOS + 2, max_overflow=0)
    yield engine
    engine.dispose()


def _emitir_en_paralelo(repository, payloads):
    barrera = threading.Barrier(len(payloads))

    def emitir(payload):
        barrera.wait(timeout=10)
        return repository.issue(payload, ISSUED_AT, build_invoice_documents)

    with ThreadPoolExecutor(max_workers=len(payloads)) as pool:
        futures = [pool.submit(emitir, payload) for payload in payloads]
        return [future.result(timeout=30) for future in futures]


def test_misma_compra_en_paralelo_produce_una_sola_factura(engine, service_engine, create_purchase):
    compra_id, usuario_id = create_purchase()
    repository = SqlInvoiceRepository(service_engine)
    payload = snapshot(compra_id=compra_id, usuario_id=usuario_id)

    resultados = _emitir_en_paralelo(repository, [payload] * HILOS)

    with engine.connect() as connection:
        filas = connection.execute(
            text("SELECT numero FROM eventpass.facturas WHERE compra_id = :c"), {"c": compra_id}
        ).all()
    assert len(filas) == 1
    assert sum(1 for r in resultados if r.created) == 1
    assert {r.summary.numero for r in resultados} == {filas[0].numero}


def test_compras_distintas_en_paralelo_reciben_numeros_unicos(
    engine, service_engine, create_purchase
):
    repository = SqlInvoiceRepository(service_engine)
    payloads = []
    for _ in range(HILOS):
        compra_id, usuario_id = create_purchase()
        payloads.append(snapshot(compra_id=compra_id, usuario_id=usuario_id))

    resultados = _emitir_en_paralelo(repository, payloads)

    numeros = [r.summary.numero for r in resultados]
    assert all(r.created for r in resultados)
    assert len(set(numeros)) == HILOS
