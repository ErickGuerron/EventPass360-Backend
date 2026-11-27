"""Repositorio de promociones con SQLAlchemy 2 Core: consultas parametrizadas y errores traducidos.

Cada operación abre una transacción acotada propia; el motor pertenece a este proceso.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from eventpass_common.errors import BadRequestError, ConflictError, DependencyUnavailableError
from eventpass_common.pagination import Page, PageRequest
from sqlalchemy import func, insert, select, update
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.domain.promocion import ESTADO_ACTIVO, Promocion, RangoSolapadoError
from src.infrastructure.persistence.tablas import promociones

logger = logging.getLogger("eventpass.promociones.db")
SQLSTATE_EXCLUSION = "23P01"
SQLSTATE_CHECK = "23514"


class PromocionesRepositorioSql:
    """Implementa ``PromocionesRepositorio`` sobre PostgreSQL. Sin motor, falla de forma cerrada."""

    def __init__(self, engine: Engine | None) -> None:
        self._engine = engine

    def listar(self, pagina: PageRequest) -> Page[Promocion]:
        with self._lectura() as conn:
            total = conn.execute(select(func.count()).select_from(promociones)).scalar_one()
            filas = conn.execute(
                select(promociones)
                .order_by(promociones.c.id)
                .limit(pagina.page_size)
                .offset(pagina.offset)
            ).mappings()
            items = [_a_dominio(fila) for fila in filas]
        return Page(items=items, total=int(total), page=pagina.page, page_size=pagina.page_size)

    def obtener(self, promocion_id: int) -> Promocion | None:
        with self._lectura() as conn:
            fila = (
                conn.execute(select(promociones).where(promociones.c.id == promocion_id))
                .mappings()
                .first()
            )
        return _a_dominio(fila) if fila is not None else None

    def listar_activas(self) -> list[Promocion]:
        with self._lectura() as conn:
            filas = conn.execute(
                select(promociones)
                .where(promociones.c.estado == ESTADO_ACTIVO)
                .order_by(promociones.c.id)
            ).mappings()
            return [_a_dominio(fila) for fila in filas]

    def insertar(self, promocion: Promocion) -> Promocion:
        with self._escritura() as conn:
            fila = (
                conn.execute(
                    insert(promociones).values(**_valores(promocion)).returning(*promociones.c)
                )
                .mappings()
                .one()
            )
        return _a_dominio(fila)

    def actualizar(self, promocion: Promocion) -> Promocion | None:
        with self._escritura() as conn:
            fila = (
                conn.execute(
                    update(promociones)
                    .where(promociones.c.id == promocion.id)
                    .values(**_valores(promocion))
                    .returning(*promociones.c)
                )
                .mappings()
                .first()
            )
        return _a_dominio(fila) if fila is not None else None

    @contextmanager
    def _lectura(self) -> Iterator[Any]:
        with self._errores_de_base(), self._motor().connect() as conn:
            yield conn

    @contextmanager
    def _escritura(self) -> Iterator[Any]:
        with self._errores_de_base(), self._motor().begin() as conn:
            yield conn

    def _motor(self) -> Engine:
        if self._engine is None:
            raise DependencyUnavailableError("La base de datos de Promociones no está configurada")
        return self._engine

    @staticmethod
    @contextmanager
    def _errores_de_base() -> Iterator[None]:
        try:
            yield
        except IntegrityError as exc:
            sqlstate = getattr(exc.orig, "sqlstate", None)
            if sqlstate == SQLSTATE_EXCLUSION:
                raise RangoSolapadoError() from exc
            if sqlstate == SQLSTATE_CHECK:
                raise BadRequestError("La promoción no cumple las reglas de rango") from exc
            raise ConflictError() from exc
        except SQLAlchemyError as exc:
            logger.warning("Error de base de datos en Promociones", extra={"check": "database"})
            raise DependencyUnavailableError() from exc


def _valores(promocion: Promocion) -> dict[str, Any]:
    return {
        "cantidad_min": promocion.cantidad_min,
        "cantidad_max": promocion.cantidad_max,
        "porcentaje": promocion.porcentaje,
        "estado": promocion.estado,
    }


def _a_dominio(fila: RowMapping) -> Promocion:
    return Promocion(
        id=int(fila["id"]),
        cantidad_min=int(fila["cantidad_min"]),
        cantidad_max=None if fila["cantidad_max"] is None else int(fila["cantidad_max"]),
        porcentaje=fila["porcentaje"],
        estado=str(fila["estado"]),
    )
