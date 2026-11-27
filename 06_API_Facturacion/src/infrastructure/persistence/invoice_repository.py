"""Adaptador PostgreSQL de facturas (SQLAlchemy Core, consultas parametrizadas)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from eventpass_common.errors import DependencyUnavailableError, NotFoundError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import func, insert, select
from sqlalchemy.engine import Connection, Engine, Row
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from src.domain.billing.numbering import format_invoice_number
from src.domain.billing.records import DocumentKind, InvoiceSummary, IssueOutcome
from src.domain.billing.repository import DocumentBuilder
from src.domain.billing.snapshot import InvoiceSnapshot
from src.infrastructure.persistence.tables import FACTURA_NUMERO_SEQ, facturas

logger = logging.getLogger("eventpass.facturacion")

_SUMMARY_COLUMNS = (
    facturas.c.id,
    facturas.c.compra_id,
    facturas.c.usuario_id,
    facturas.c.numero,
    facturas.c.fecha,
    facturas.c.estado,
)


class SqlInvoiceRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def issue(
        self,
        snapshot: InvoiceSnapshot,
        issued_at: datetime,
        build_documents: DocumentBuilder,
    ) -> IssueOutcome:
        try:
            with self._engine.begin() as connection:
                existing = _find_by_compra(connection, snapshot.compra_id)
                if existing is not None:
                    return IssueOutcome(summary=existing, created=False)
                sequence_value = connection.execute(
                    select(FACTURA_NUMERO_SEQ.next_value())
                ).scalar_one()
                numero = format_invoice_number(sequence_value)
                documents = build_documents(numero, issued_at, snapshot)
                row = connection.execute(
                    insert(facturas)
                    .values(
                        compra_id=snapshot.compra_id,
                        usuario_id=snapshot.usuario_id,
                        numero=numero,
                        fecha=issued_at,
                        xml=documents.xml,
                        pdf=documents.pdf,
                        estado="EMITIDA",
                    )
                    .returning(*_SUMMARY_COLUMNS)
                ).one()
                return IssueOutcome(summary=_to_summary(row), created=True)
        except IntegrityError:
            # Otra emisión concurrente de la misma compra ganó la carrera (UNIQUE compra_id),
            # o la compra padre no existe. Se devuelve la factura existente si la hay.
            return self._recover_after_conflict(snapshot.compra_id)
        except SQLAlchemyError as error:
            logger.error(
                "fallo de base de datos al emitir factura",
                extra={"error_type": type(error).__name__},
            )
            raise DependencyUnavailableError() from error

    def find_summary(self, invoice_id: int) -> InvoiceSummary | None:
        with _database_errors(), self._engine.connect() as connection:
            row = connection.execute(
                select(*_SUMMARY_COLUMNS).where(facturas.c.id == invoice_id)
            ).one_or_none()
        return _to_summary(row) if row is not None else None

    def find_document(self, invoice_id: int, kind: DocumentKind) -> bytes | None:
        column = facturas.c.xml if kind == "xml" else facturas.c.pdf
        with _database_errors(), self._engine.connect() as connection:
            value = connection.execute(
                select(column).where(facturas.c.id == invoice_id)
            ).scalar_one_or_none()
        return bytes(value) if value is not None else None

    def list_invoices(
        self,
        *,
        usuario_id: int | None,
        compra_id: int | None,
        page: PageRequest,
    ) -> Page[InvoiceSummary]:
        filters = []
        if usuario_id is not None:
            filters.append(facturas.c.usuario_id == usuario_id)
        if compra_id is not None:
            filters.append(facturas.c.compra_id == compra_id)
        with _database_errors(), self._engine.connect() as connection:
            total = connection.execute(
                select(func.count()).select_from(facturas).where(*filters)
            ).scalar_one()
            rows = connection.execute(
                select(*_SUMMARY_COLUMNS)
                .where(*filters)
                .order_by(facturas.c.id.desc())
                .limit(page.page_size)
                .offset(page.offset)
            ).all()
        return Page(
            items=[_to_summary(row) for row in rows],
            total=total,
            page=page.page,
            page_size=page.page_size,
        )

    def _recover_after_conflict(self, compra_id: int) -> IssueOutcome:
        with _database_errors(), self._engine.connect() as connection:
            existing = _find_by_compra(connection, compra_id)
        if existing is None:
            raise NotFoundError("La compra no existe para facturar")
        return IssueOutcome(summary=existing, created=False)


def _find_by_compra(connection: Connection, compra_id: int) -> InvoiceSummary | None:
    row = connection.execute(
        select(*_SUMMARY_COLUMNS).where(facturas.c.compra_id == compra_id)
    ).one_or_none()
    return _to_summary(row) if row is not None else None


def _to_summary(row: Row) -> InvoiceSummary:
    return InvoiceSummary(
        id=row.id,
        compra_id=row.compra_id,
        usuario_id=row.usuario_id,
        numero=row.numero,
        fecha=row.fecha,
        estado=row.estado,
    )


@contextmanager
def _database_errors() -> Iterator[None]:
    """Traduce fallos de BD a error de disponibilidad sin exponer detalles internos."""
    try:
        yield
    except SQLAlchemyError as error:
        logger.error(
            "fallo de base de datos en facturación", extra={"error_type": type(error).__name__}
        )
        raise DependencyUnavailableError() from error
