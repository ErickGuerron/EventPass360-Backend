"""Stock contra PostgreSQL real: descuento atómico, idempotencia durable y concurrencia (CP-14)."""

from __future__ import annotations

import threading

import pytest
from eventpass_common.errors import ConflictError
from src.features.stock.handler import StockHandler
from src.features.stock.model import StockLine
from src.features.stock.schema import StockCommand
from src.infrastructure.persistence.database import Database
from src.infrastructure.persistence.stock_repository import PostgresStockUnitOfWork

from tests.integration.support import (
    count_operations,
    create_ticket,
    new_compra_id,
    read_stock,
    requires_database,
)

pytestmark = [pytest.mark.integration, requires_database]


def _handler(database: Database) -> StockHandler:
    return StockHandler(PostgresStockUnitOfWork(database))


def _command(compra_id: int, *lines: tuple[int, int]) -> StockCommand:
    return StockCommand(
        compra_id=compra_id,
        lines=tuple(StockLine(tipo_entrada_id=t, cantidad=c) for t, c in lines),
    )


def _run_concurrently(actions):
    """Lanza las acciones a la vez (barrera) y devuelve (resultados, errores) por índice."""
    barrier = threading.Barrier(len(actions))
    results: list = [None] * len(actions)
    errors: list = [None] * len(actions)

    def worker(index, action):
        try:
            barrier.wait(timeout=10)
            results[index] = action()
        except Exception as exc:  # noqa: BLE001 - la prueba decide qué error es válido
            errors[index] = exc

    threads = [
        threading.Thread(target=worker, args=(index, action))
        for index, action in enumerate(actions)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results, errors


def test_discount_decrements_stock_in_database(engine, database, catalog, compra_ids):
    ticket = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    compra_ids.append(compra_id := new_compra_id())

    result = _handler(database).discount(_command(compra_id, (ticket, 3)))

    assert result["items"] == [{"tipo_entrada_id": ticket, "cantidad": 3, "stock": 7}]
    assert read_stock(engine, ticket) == 7


def test_insufficient_stock_leaves_every_line_and_the_ledger_unchanged(
    engine, database, catalog, compra_ids
):
    first = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    second = create_ticket(engine, catalog["evento_id"], "VIP", stock=1)
    compra_ids.append(compra_id := new_compra_id())

    with pytest.raises(ConflictError) as caught:
        _handler(database).discount(_command(compra_id, (first, 5), (second, 2)))

    assert caught.value.code == "INSUFFICIENT_STOCK"
    assert read_stock(engine, first) == 10
    assert read_stock(engine, second) == 1
    assert count_operations(engine, compra_id) == 0


def test_retry_with_same_payload_does_not_discount_twice(engine, database, catalog, compra_ids):
    ticket = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    compra_ids.append(compra_id := new_compra_id())
    handler = _handler(database)

    first = handler.discount(_command(compra_id, (ticket, 4)))
    second = handler.discount(_command(compra_id, (ticket, 4)))

    assert second == first
    assert read_stock(engine, ticket) == 6
    assert count_operations(engine, compra_id) == 1


def test_same_compra_with_other_payload_is_conflict_and_changes_nothing(
    engine, database, catalog, compra_ids
):
    ticket = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    compra_ids.append(compra_id := new_compra_id())
    handler = _handler(database)
    handler.discount(_command(compra_id, (ticket, 4)))

    with pytest.raises(ConflictError) as caught:
        handler.discount(_command(compra_id, (ticket, 1)))

    assert caught.value.code == "CONFLICT"
    assert read_stock(engine, ticket) == 6


def test_reposicion_restores_stock_once(engine, database, catalog, compra_ids):
    ticket = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    compra_ids.append(compra_id := new_compra_id())
    handler = _handler(database)
    handler.discount(_command(compra_id, (ticket, 3)))

    first = handler.restock(_command(compra_id, (ticket, 3)))
    retry = handler.restock(_command(compra_id, (ticket, 3)))

    assert retry == first
    assert read_stock(engine, ticket) == 10


def test_last_ticket_bought_concurrently_is_won_by_exactly_one_request(
    engine, database, catalog, compra_ids
):
    ticket = create_ticket(engine, catalog["evento_id"], "Ultima", stock=1)
    first_compra, second_compra = new_compra_id(), new_compra_id()
    compra_ids.extend([first_compra, second_compra])
    handler = _handler(database)

    results, errors = _run_concurrently(
        [
            lambda: handler.discount(_command(first_compra, (ticket, 1))),
            lambda: handler.discount(_command(second_compra, (ticket, 1))),
        ]
    )

    winners = [r for r in results if r is not None]
    losers = [e for e in errors if e is not None]
    assert len(winners) == 1
    assert len(losers) == 1
    assert isinstance(losers[0], ConflictError)
    assert losers[0].code == "INSUFFICIENT_STOCK"
    assert read_stock(engine, ticket) == 0


def test_same_request_id_concurrently_discounts_once(engine, database, catalog, compra_ids):
    ticket = create_ticket(engine, catalog["evento_id"], "General", stock=10)
    compra_ids.append(compra_id := new_compra_id())
    handler = _handler(database)

    results, errors = _run_concurrently(
        [
            lambda: handler.discount(_command(compra_id, (ticket, 2))),
            lambda: handler.discount(_command(compra_id, (ticket, 2))),
        ]
    )

    assert all(error is None for error in errors)
    assert results[0] == results[1]
    assert read_stock(engine, ticket) == 8
    assert count_operations(engine, compra_id) == 1
