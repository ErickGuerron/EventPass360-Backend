"""Numeración de facturas: FAC-000000001 a partir del valor de eventpass.factura_numero_seq."""

from __future__ import annotations

INVOICE_NUMBER_PREFIX = "FAC-"
INVOICE_NUMBER_WIDTH = 9


def format_invoice_number(sequence_value: int) -> str:
    if sequence_value < 1:
        raise ValueError("El valor de secuencia de factura debe ser positivo")
    return f"{INVOICE_NUMBER_PREFIX}{sequence_value:0{INVOICE_NUMBER_WIDTH}d}"
