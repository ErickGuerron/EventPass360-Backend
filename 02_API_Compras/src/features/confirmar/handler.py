"""Caso de uso POST /api/compras: confirmación idempotente con compensación.

Orden: cotizar (precio y stock) → guardar PENDIENTE → descontar stock → emitir factura → CONFIRMADA.
- Stock insuficiente: la compra queda FALLIDA y no se descuenta nada.
- Fallo de Eventos al descontar: la compra queda PENDIENTE y se reanuda al reintentar con la misma
  solicitud (el descuento es idempotente por compra).
- Fallo al facturar: se repone el stock. Si la reposición también falla, la compra queda
  COMPENSACION_PENDIENTE para revisión, nunca marcada como completada.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from uuid import UUID

from eventpass_common.errors import ConflictError, DependencyUnavailableError
from src.features.confirmar.model import (
    ESTADO_COMPENSACION_PENDIENTE,
    ESTADO_CONFIRMADA,
    ESTADO_FALLIDA,
    ESTADO_PENDIENTE,
    Purchase,
    PurchaseLine,
    request_hash,
)
from src.features.confirmar.ports import (
    CustomerDirectory,
    DuplicateRequestError,
    EventDirectory,
    InvoicePort,
    PurchaseRepository,
    StockPort,
)
from src.features.cotizacion.domain import QuoteLine, RequestedItem
from src.features.cotizacion.handler import CotizarHandler
from src.features.cotizacion.ports import RequestContext

MOTIVO_STOCK = "Stock insuficiente"
MOTIVO_FACTURA = "No se pudo emitir la factura"
MOTIVO_COMPENSACION = "Factura fallida y reposición de stock pendiente"


class ConfirmarCompraHandler:
    def __init__(
        self,
        *,
        quotes: CotizarHandler,
        events: EventDirectory,
        customers: CustomerDirectory,
        purchases: PurchaseRepository,
        stock: StockPort,
        invoices: InvoicePort,
    ) -> None:
        self._quotes = quotes
        self._events = events
        self._customers = customers
        self._purchases = purchases
        self._stock = stock
        self._invoices = invoices

    def confirmar(
        self,
        usuario_id: int,
        solicitud_id: UUID,
        items: Sequence[RequestedItem],
        context: RequestContext,
    ) -> tuple[Purchase, bool]:
        """Devuelve la compra y ``True`` si se creó en esta llamada, ``False`` si fue repetición."""
        digest = request_hash(items)
        existing = self._purchases.find_by_request(usuario_id, solicitud_id)
        if existing is not None:
            return self._resume(existing, digest, context), False

        quote = self._quotes.cotizar(items, context)
        pending = Purchase(
            usuario_id=usuario_id,
            solicitud_id=solicitud_id,
            hash_solicitud=digest,
            estado=ESTADO_PENDIENTE,
            subtotal=quote.subtotal,
            descuento=quote.descuento,
            base_imponible=quote.base_imponible,
            iva=quote.iva,
            total=quote.total,
            lineas=self._snapshot_lines(quote.lineas, context),
        )
        try:
            saved = self._purchases.create_pending(pending)
        except DuplicateRequestError:
            raced = self._purchases.find_by_request(usuario_id, solicitud_id)
            if raced is None:
                raise DependencyUnavailableError() from None
            return self._resume(raced, digest, context), False
        return self._run(saved, context), True

    def _resume(self, existing: Purchase, digest: str, context: RequestContext) -> Purchase:
        if existing.hash_solicitud != digest:
            raise ConflictError(
                "La solicitud ya se usó con otro contenido.", code="IDEMPOTENCY_CONFLICT"
            )
        if existing.estado == ESTADO_PENDIENTE:
            return self._run(existing, context)
        return existing

    def _run(self, purchase: Purchase, context: RequestContext) -> Purchase:
        assert purchase.id is not None
        self._discount(purchase, context)
        factura_id = self._invoice(purchase, context)
        self._purchases.set_state(purchase.id, ESTADO_CONFIRMADA)
        return replace(purchase, estado=ESTADO_CONFIRMADA, factura_id=factura_id)

    def _discount(self, purchase: Purchase, context: RequestContext) -> None:
        assert purchase.id is not None
        try:
            self._stock.discount(purchase.id, purchase.lineas, context)
        except ConflictError:
            self._purchases.set_state(purchase.id, ESTADO_FALLIDA, motivo_error=MOTIVO_STOCK)
            raise

    def _invoice(self, purchase: Purchase, context: RequestContext) -> int:
        try:
            customer = self._customers.get_customer(purchase.usuario_id, context)
            return self._invoices.issue(purchase, customer, context)
        except Exception:
            self._compensate(purchase, context)
            raise

    def _compensate(self, purchase: Purchase, context: RequestContext) -> None:
        assert purchase.id is not None
        try:
            self._stock.restock(purchase.id, purchase.lineas, context)
        except Exception:
            self._purchases.set_state(
                purchase.id, ESTADO_COMPENSACION_PENDIENTE, motivo_error=MOTIVO_COMPENSACION
            )
            return
        self._purchases.set_state(purchase.id, ESTADO_FALLIDA, motivo_error=MOTIVO_FACTURA)

    def _snapshot_lines(
        self, quote_lines: Sequence[QuoteLine], context: RequestContext
    ) -> tuple[PurchaseLine, ...]:
        snapshot: list[PurchaseLine] = []
        for line in quote_lines:
            details = self._events.describe_ticket(line.tipo_entrada_id, context)
            snapshot.append(
                PurchaseLine(
                    tipo_entrada_id=line.tipo_entrada_id,
                    evento_nombre=details.evento_nombre,
                    tipo_nombre=details.tipo_nombre,
                    cantidad=line.cantidad,
                    precio_unitario=line.precio_unitario,
                    importe=line.importe,
                )
            )
        return tuple(snapshot)
