"""Aritmética monetaria de facturación: Decimal, dos decimales y ROUND_HALF_UP (RN-05)."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

from src.domain.billing.errors import BillingValidationError

CENT = Decimal("0.01")
IVA_RATE = Decimal("0.15")
MAX_AMOUNT = Decimal("9999999999.99")
_AMOUNT_PATTERN = re.compile(r"[0-9]{1,10}(?:\.[0-9]{1,2})?")


def parse_amount(raw: object, field: str = "importe") -> Decimal:
    """Acepta solo cadenas decimales no negativas; nunca floats ni notación científica."""
    if not isinstance(raw, str) or not _AMOUNT_PATTERN.fullmatch(raw):
        raise BillingValidationError(
            f"{field} debe ser una cadena decimal positiva con hasta dos decimales"
        )
    return Decimal(raw)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def format_amount(value: Decimal) -> str:
    return f"{round_money(value):.2f}"
