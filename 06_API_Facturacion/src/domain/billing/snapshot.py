"""Snapshot monetario autorizado de una compra y su validación de cuadre (RN-05, RN-10, RN-11).

Reglas: subtotal = suma(cantidad × precio unitario); base = subtotal − descuento;
IVA = redondear(base × 0.15); total = base + IVA. El descuento no es recalculable aquí porque
depende del porcentaje de promoción vigente en Compras; se valida solo su rango [0, subtotal].
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from src.domain.billing.errors import BillingValidationError
from src.domain.billing.money import IVA_RATE, MAX_AMOUNT, round_money


@dataclass(frozen=True, slots=True)
class InvoiceCustomer:
    nombre: str
    correo: str


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    evento_nombre: str
    tipo_nombre: str
    cantidad: int
    precio_unitario: Decimal

    @property
    def subtotal(self) -> Decimal:
        return round_money(self.cantidad * self.precio_unitario)


@dataclass(frozen=True, slots=True)
class InvoiceSnapshot:
    compra_id: int
    usuario_id: int
    cliente: InvoiceCustomer
    lineas: tuple[InvoiceLine, ...]
    subtotal: Decimal
    descuento: Decimal
    base_imponible: Decimal
    iva: Decimal
    total: Decimal


def validate_snapshot_totals(snapshot: InvoiceSnapshot) -> None:
    """Lanza BillingValidationError si algún importe no cuadra con las reglas de cálculo."""
    if not snapshot.lineas:
        raise BillingValidationError("La factura debe tener al menos una línea")
    expected_subtotal = round_money(sum((line.subtotal for line in snapshot.lineas), Decimal(0)))
    _require_equal("subtotal", snapshot.subtotal, expected_subtotal)
    if not Decimal(0) <= snapshot.descuento <= snapshot.subtotal:
        raise BillingValidationError("descuento debe estar entre 0 y el subtotal")
    expected_base = round_money(snapshot.subtotal - snapshot.descuento)
    _require_equal("base_imponible", snapshot.base_imponible, expected_base)
    expected_iva = round_money(expected_base * IVA_RATE)
    _require_equal("iva", snapshot.iva, expected_iva)
    expected_total = round_money(expected_base + expected_iva)
    _require_equal("total", snapshot.total, expected_total)
    if expected_total > MAX_AMOUNT:
        raise BillingValidationError("El total excede el máximo admitido")


def _require_equal(field: str, given: Decimal, expected: Decimal) -> None:
    if round_money(given) != expected:
        raise BillingValidationError(f"El campo {field} no cuadra con el snapshot")
