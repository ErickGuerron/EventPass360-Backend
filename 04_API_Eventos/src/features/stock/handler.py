"""Casos de uso de stock interno: descuento y reposición en una transacción por solicitud.

Reglas:
- Un lote se aplica completo o no se aplica (rollback si cualquier línea falla).
- Idempotencia durable por (compra_id, tipo): reintento con el mismo payload devuelve el
  resultado guardado sin tocar stock; payload distinto da 409.
- Reposición: exige un DESCUENTO previo para la compra cuyo payload coincida exactamente, y se
  aplica una sola vez.
- Las filas se bloquean en orden de id (FOR UPDATE) para evitar interbloqueos.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager
from typing import Any, Protocol

from eventpass_common.errors import ConflictError, NotFoundError

from src.features.stock.model import (
    DESCUENTO,
    REPOSICION,
    StockLine,
    StoredOperation,
    canonical_payload,
    group_lines,
)
from src.features.stock.schema import StockCommand

INSUFFICIENT_STOCK_CODE = "INSUFFICIENT_STOCK"
INSUFFICIENT_STOCK_MESSAGE = "Stock insuficiente"
OTHER_CONTENT_MESSAGE = "La solicitud ya existe con otro contenido"
NO_DESCUENTO_MESSAGE = "No existe un descuento previo para esta compra"
REPOSICION_MISMATCH_MESSAGE = "La reposición debe coincidir con el descuento de la compra"
MISSING_TICKET_MESSAGE = "Tipo de entrada inexistente"


class StockTransaction(Protocol):
    def insert_operation(self, compra_id: int, tipo: str, payload: dict[str, Any]) -> int | None:
        """Inserta la operación; None si (compra_id, tipo) ya existe (idempotencia)."""

    def find_operation(self, compra_id: int, tipo: str) -> StoredOperation | None: ...

    def lock_tickets(self, ids: Sequence[int]) -> set[int]:
        """Bloquea en orden de id las filas existentes y devuelve sus ids."""

    def adjust_stock(self, ticket_id: int, delta: int) -> int | None:
        """Suma delta al stock solo si el resultado no es negativo; None si no se aplicó."""

    def save_result(self, operation_id: int, resultado: dict[str, Any]) -> None: ...


class StockUnitOfWork(Protocol):
    def transaction(self) -> AbstractContextManager[StockTransaction]: ...


class StockHandler:
    def __init__(self, unit_of_work: StockUnitOfWork) -> None:
        self._uow = unit_of_work

    def discount(self, command: StockCommand) -> dict[str, Any]:
        return self._apply(command, DESCUENTO)

    def restock(self, command: StockCommand) -> dict[str, Any]:
        return self._apply(command, REPOSICION)

    def _apply(self, command: StockCommand, tipo: str) -> dict[str, Any]:
        lines = group_lines(command.lines)
        payload = canonical_payload(lines)
        with self._uow.transaction() as tx:
            operation_id = tx.insert_operation(command.compra_id, tipo, payload)
            if operation_id is None:
                return _replay(tx.find_operation(command.compra_id, tipo), payload)
            if tipo == REPOSICION:
                _require_matching_discount(tx, command.compra_id, payload)
            _require_existing_tickets(tx, lines)
            sign = -1 if tipo == DESCUENTO else 1
            items = [_apply_line(tx, line, sign * line.cantidad) for line in lines]
            resultado = {"compra_id": command.compra_id, "tipo_operacion": tipo, "items": items}
            tx.save_result(operation_id, resultado)
            return resultado


def _replay(stored: StoredOperation | None, payload: dict[str, Any]) -> dict[str, Any]:
    if stored is None or stored.resultado is None:
        raise ConflictError("La operación de stock está en curso; reintente más tarde")
    if stored.payload != payload:
        raise ConflictError(OTHER_CONTENT_MESSAGE)
    return stored.resultado


def _require_matching_discount(
    tx: StockTransaction, compra_id: int, payload: dict[str, Any]
) -> None:
    discount = tx.find_operation(compra_id, DESCUENTO)
    if discount is None:
        raise ConflictError(NO_DESCUENTO_MESSAGE)
    if discount.payload != payload:
        raise ConflictError(REPOSICION_MISMATCH_MESSAGE)


def _require_existing_tickets(tx: StockTransaction, lines: Sequence[StockLine]) -> None:
    requested = [line.tipo_entrada_id for line in lines]
    found = tx.lock_tickets(requested)
    if any(ticket_id not in found for ticket_id in requested):
        raise NotFoundError(MISSING_TICKET_MESSAGE)


def _apply_line(tx: StockTransaction, line: StockLine, delta: int) -> dict[str, int]:
    remaining = tx.adjust_stock(line.tipo_entrada_id, delta)
    if remaining is None:
        raise ConflictError(INSUFFICIENT_STOCK_MESSAGE, code=INSUFFICIENT_STOCK_CODE)
    return {
        "tipo_entrada_id": line.tipo_entrada_id,
        "cantidad": line.cantidad,
        "stock": remaining,
    }
