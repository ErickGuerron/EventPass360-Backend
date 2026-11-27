"""Reglas puras del stock interno: agrupación de líneas (RN-07) y payload idempotente."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

DESCUENTO = "DESCUENTO"
REPOSICION = "REPOSICION"


@dataclass(frozen=True, slots=True)
class StockLine:
    tipo_entrada_id: int
    cantidad: int


@dataclass(frozen=True, slots=True)
class StoredOperation:
    id: int
    compra_id: int
    tipo: str
    payload: dict[str, Any]
    resultado: dict[str, Any] | None


def group_lines(lines: Iterable[StockLine]) -> tuple[StockLine, ...]:
    """Suma las líneas repetidas por tipo de entrada y ordena por id (orden de bloqueo)."""
    totals: defaultdict[int, int] = defaultdict(int)
    for line in lines:
        totals[line.tipo_entrada_id] += line.cantidad
    return tuple(
        StockLine(tipo_entrada_id=ticket_id, cantidad=totals[ticket_id])
        for ticket_id in sorted(totals)
    )


def canonical_payload(lines: tuple[StockLine, ...]) -> dict[str, Any]:
    """Representación estable para comparar solicitudes repetidas con la misma compra_id."""
    return {
        "items": [
            {"tipo_entrada_id": line.tipo_entrada_id, "cantidad": line.cantidad} for line in lines
        ]
    }
