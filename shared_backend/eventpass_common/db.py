"""Fábrica de conexiones PostgreSQL con pool limitado y comprobación de preparación."""

from __future__ import annotations

import logging
from collections.abc import Callable

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from eventpass_common.config import ServiceSettings

logger = logging.getLogger("eventpass.db")
ReadinessCheck = Callable[[], bool]
CONNECT_TIMEOUT_SECONDS = 2


def create_database_engine(settings: ServiceSettings, database_url: str) -> Engine:
    """Crea un engine propio del proceso; nunca se comparte entre servicios."""
    return create_engine(
        database_url,
        pool_size=settings.database_pool_size,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": CONNECT_TIMEOUT_SECONDS,
            "application_name": f"eventpass-{settings.service_name}",
        },
    )


def database_readiness(settings: ServiceSettings) -> ReadinessCheck:
    """Devuelve la comprobación de readiness de la BD propia del servicio.

    Sin ``DATABASE_URL`` la comprobación falla de forma controlada en lugar de
    simular disponibilidad.
    """
    if settings.database_url is None:
        return lambda: False
    engine = create_database_engine(settings, settings.database_url)

    def check() -> bool:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            logger.warning("Comprobación de base de datos fallida", extra={"check": "database"})
            return False
        return True

    return check
