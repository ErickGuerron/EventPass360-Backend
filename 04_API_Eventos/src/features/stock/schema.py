"""Contrato interno de stock: { compra_id, items: [{ tipo_entrada_id, cantidad }] } (RN-07)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from eventpass_common.errors import BadRequestError

from src.features.stock.model import StockLine
from src.validation import as_integer, reject_unknown_fields, require_object


@dataclass(frozen=True, slots=True)
class StockCommand:
    compra_id: int
    lines: tuple[StockLine, ...]


def parse_stock_command(body: Mapping[str, Any]) -> StockCommand:
    reject_unknown_fields(require_object(body), {"compra_id", "items"})
    compra_id = as_integer(body.get("compra_id"), "compra_id", minimum=1)
    items = body.get("items")
    if not isinstance(items, list) or not items:
        raise BadRequestError("items debe ser una lista con al menos una línea")
    return StockCommand(compra_id=compra_id, lines=tuple(_parse_line(item) for item in items))


def _parse_line(item: object) -> StockLine:
    line = require_object(item)
    reject_unknown_fields(line, {"tipo_entrada_id", "cantidad"})
    return StockLine(
        tipo_entrada_id=as_integer(line.get("tipo_entrada_id"), "tipo_entrada_id", minimum=1),
        cantidad=as_integer(line.get("cantidad"), "cantidad", minimum=1),
    )
