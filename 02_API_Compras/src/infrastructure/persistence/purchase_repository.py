"""Repositorio PostgreSQL de compras y sus líneas, con consultas parametrizadas."""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from eventpass_common.errors import DependencyUnavailableError
from sqlalchemy import insert, select, update
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from src.features.confirmar.model import Purchase, PurchaseLine
from src.features.confirmar.ports import DuplicateRequestError
from src.infrastructure.persistence.tables import compras, detalle_compra

logger = logging.getLogger("eventpass.compras.repository")
SOLICITUD_UNIQUE_CONSTRAINT = "uq_compras_usuario_solicitud"
LIST_LIMIT_PER_USER = 100
LIST_LIMIT_ALL = 200
_CENTS = Decimal("0.01")


class SqlAlchemyPurchaseRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def find_by_request(self, usuario_id: int, solicitud_id: UUID) -> Purchase | None:
        statement = select(compras).where(
            compras.c.usuario_id == usuario_id, compras.c.solicitud_id == solicitud_id
        )
        return self._one(statement, "find_by_request")

    def create_pending(self, purchase: Purchase) -> Purchase:
        try:
            with self._engine.begin() as connection:
                row = connection.execute(
                    insert(compras)
                    .values(
                        usuario_id=purchase.usuario_id,
                        solicitud_id=purchase.solicitud_id,
                        hash_solicitud=purchase.hash_solicitud,
                        subtotal=purchase.subtotal,
                        descuento=purchase.descuento,
                        base_imponible=purchase.base_imponible,
                        iva=purchase.iva,
                        total=purchase.total,
                        estado=purchase.estado,
                    )
                    .returning(compras.c.id, compras.c.fecha)
                ).one()
                connection.execute(
                    insert(detalle_compra),
                    [_line_values(row.id, line) for line in purchase.lineas],
                )
        except IntegrityError as exc:
            if _violates(exc, SOLICITUD_UNIQUE_CONSTRAINT):
                raise DuplicateRequestError() from exc
            raise _database_unavailable("create_pending") from exc
        except SQLAlchemyError as exc:
            raise _database_unavailable("create_pending") from exc
        return replace(purchase, id=int(row.id), fecha=row.fecha)

    def set_state(self, purchase_id: int, estado: str, *, motivo_error: str | None = None) -> None:
        statement = (
            update(compras)
            .where(compras.c.id == purchase_id)
            .values(estado=estado, motivo_error=motivo_error)
        )
        try:
            with self._engine.begin() as connection:
                connection.execute(statement)
        except SQLAlchemyError as exc:
            raise _database_unavailable("set_state") from exc

    def get(self, purchase_id: int) -> Purchase | None:
        return self._one(select(compras).where(compras.c.id == purchase_id), "get")

    def list_for_user(self, usuario_id: int) -> list[Purchase]:
        statement = (
            select(compras)
            .where(compras.c.usuario_id == usuario_id)
            .order_by(compras.c.fecha.desc(), compras.c.id.desc())
            .limit(LIST_LIMIT_PER_USER)
        )
        return self._many(statement, "list_for_user")

    def list_all(self) -> list[Purchase]:
        statement = (
            select(compras)
            .order_by(compras.c.fecha.desc(), compras.c.id.desc())
            .limit(LIST_LIMIT_ALL)
        )
        return self._many(statement, "list_all")

    def _one(self, statement: Any, operation: str) -> Purchase | None:
        purchases = self._many(statement, operation)
        return purchases[0] if purchases else None

    def _many(self, statement: Any, operation: str) -> list[Purchase]:
        try:
            with self._engine.connect() as connection:
                rows = connection.execute(statement).mappings().all()
                return _hydrate(connection, rows)
        except SQLAlchemyError as exc:
            raise _database_unavailable(operation) from exc


class UnavailableCompraRepository:
    """Sustituto sin DATABASE_URL: responde 503 controlado en vez de simular disponibilidad."""

    def find_by_request(self, usuario_id: int, solicitud_id: UUID) -> Purchase | None:
        raise DependencyUnavailableError("Base de datos no configurada")

    def create_pending(self, purchase: Purchase) -> Purchase:
        raise DependencyUnavailableError("Base de datos no configurada")

    def set_state(self, purchase_id: int, estado: str, *, motivo_error: str | None = None) -> None:
        raise DependencyUnavailableError("Base de datos no configurada")

    def get(self, purchase_id: int) -> Purchase | None:
        raise DependencyUnavailableError("Base de datos no configurada")

    def list_for_user(self, usuario_id: int) -> list[Purchase]:
        raise DependencyUnavailableError("Base de datos no configurada")

    def list_all(self) -> list[Purchase]:
        raise DependencyUnavailableError("Base de datos no configurada")


def _hydrate(connection: Connection, rows: list[Any]) -> list[Purchase]:
    if not rows:
        return []
    ids = [int(row["id"]) for row in rows]
    lines_by_purchase: defaultdict[int, list[PurchaseLine]] = defaultdict(list)
    line_rows = connection.execute(
        select(detalle_compra)
        .where(detalle_compra.c.compra_id.in_(ids))
        .order_by(detalle_compra.c.id)
    ).mappings()
    for line_row in line_rows:
        lines_by_purchase[int(line_row["compra_id"])].append(_to_line(line_row))
    return [_to_purchase(row, tuple(lines_by_purchase[int(row["id"])])) for row in rows]


def _to_line(row: Any) -> PurchaseLine:
    unit_price = Decimal(row["precio_unitario"])
    quantity = int(row["cantidad"])
    return PurchaseLine(
        tipo_entrada_id=int(row["tipo_entrada_id"]),
        evento_nombre=str(row["evento_nombre"]),
        tipo_nombre=str(row["tipo_nombre"]),
        cantidad=quantity,
        precio_unitario=unit_price,
        importe=(unit_price * quantity).quantize(_CENTS, rounding=ROUND_HALF_UP),
    )


def _to_purchase(row: Any, lines: tuple[PurchaseLine, ...]) -> Purchase:
    return Purchase(
        id=int(row["id"]),
        usuario_id=int(row["usuario_id"]),
        solicitud_id=row["solicitud_id"],
        hash_solicitud=str(row["hash_solicitud"]),
        estado=str(row["estado"]),
        subtotal=Decimal(row["subtotal"]),
        descuento=Decimal(row["descuento"]),
        base_imponible=Decimal(row["base_imponible"]),
        iva=Decimal(row["iva"]),
        total=Decimal(row["total"]),
        lineas=lines,
        fecha=row["fecha"],
        motivo_error=row["motivo_error"],
    )


def _line_values(compra_id: int, line: PurchaseLine) -> dict[str, Any]:
    return {
        "compra_id": compra_id,
        "tipo_entrada_id": line.tipo_entrada_id,
        "evento_nombre": line.evento_nombre,
        "tipo_nombre": line.tipo_nombre,
        "cantidad": line.cantidad,
        "precio_unitario": line.precio_unitario,
    }


def _violates(error: IntegrityError, constraint: str) -> bool:
    diagnostics = getattr(error.orig, "diag", None)
    return getattr(diagnostics, "constraint_name", None) == constraint


def _database_unavailable(operation: str) -> DependencyUnavailableError:
    logger.error("Fallo de base de datos", extra={"operation": operation})
    return DependencyUnavailableError("Base de datos no disponible temporalmente")
