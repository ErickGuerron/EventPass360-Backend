"""Concepto de dominio Tipo de entrada: precio Decimal y stock entero no negativo."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class TicketType:
    id: int
    evento_id: int
    tipo: str
    precio: Decimal
    stock: int
