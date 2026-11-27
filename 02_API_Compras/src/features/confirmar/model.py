"""Dominio de la compra: líneas con snapshot, estados y huella idempotente de la solicitud."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from src.features.cotizacion.domain import RequestedItem, group_requested_items

ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_CONFIRMADA = "CONFIRMADA"
ESTADO_FALLIDA = "FALLIDA"
ESTADO_COMPENSACION_PENDIENTE = "COMPENSACION_PENDIENTE"


@dataclass(frozen=True, slots=True)
class PurchaseLine:
    """Precio y nombres copiados al confirmar: no cambian si el catálogo cambia después."""

    tipo_entrada_id: int
    evento_nombre: str
    tipo_nombre: str
    cantidad: int
    precio_unitario: Decimal
    importe: Decimal


@dataclass(frozen=True, slots=True)
class Customer:
    nombre: str
    correo: str


@dataclass(frozen=True, slots=True)
class Purchase:
    usuario_id: int
    solicitud_id: UUID
    hash_solicitud: str
    estado: str
    subtotal: Decimal
    descuento: Decimal
    base_imponible: Decimal
    iva: Decimal
    total: Decimal
    lineas: tuple[PurchaseLine, ...]
    id: int | None = None
    fecha: datetime | None = None
    factura_id: int | None = None
    motivo_error: str | None = None


def request_hash(items: Sequence[RequestedItem]) -> str:
    """Huella del contenido: el mismo carrito en otro orden produce la misma huella."""
    grouped = sorted(group_requested_items(items), key=lambda item: item.tipo_entrada_id)
    canonical = json.dumps(
        [[item.tipo_entrada_id, item.cantidad] for item in grouped],
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()
