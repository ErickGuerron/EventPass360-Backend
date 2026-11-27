"""Repositorio PostgreSQL de usuarios y roles propios del servicio Usuarios."""

from __future__ import annotations

import logging
from typing import Any

from eventpass_common.errors import DependencyUnavailableError
from sqlalchemy import insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.infrastructure.persistence.tables import roles, usuarios
from src.ports import (
    STATUS_ACTIVE,
    CustomerProfile,
    EmailAlreadyRegisteredError,
    StoredCredentials,
)

logger = logging.getLogger("eventpass.usuarios.repository")
EMAIL_UNIQUE_CONSTRAINT = "uq_usuarios_correo"


class SqlAlchemyUserRepository:
    """Consultas parametrizadas sobre el engine propio del proceso; sin SQL en rutas."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def find_role_id(self, nombre: str) -> int | None:
        statement = select(roles.c.id).where(roles.c.nombre == nombre, roles.c.activo.is_(True))
        try:
            with self._engine.connect() as connection:
                return connection.execute(statement).scalar_one_or_none()
        except SQLAlchemyError as exc:
            raise _database_unavailable("find_role_id") from exc

    def insert_user(self, *, nombre: str, correo: str, password_hash: str, rol_id: int) -> int:
        statement = (
            insert(usuarios)
            .values(
                rol_id=rol_id,
                nombre=nombre,
                correo=correo,
                password_hash=password_hash,
                estado=STATUS_ACTIVE,
            )
            .returning(usuarios.c.id)
        )
        try:
            with self._engine.begin() as connection:
                return connection.execute(statement).scalar_one()
        except IntegrityError as exc:
            if _violates(exc, EMAIL_UNIQUE_CONSTRAINT):
                raise EmailAlreadyRegisteredError(correo) from exc
            raise _database_unavailable("insert_user") from exc
        except SQLAlchemyError as exc:
            raise _database_unavailable("insert_user") from exc

    def find_credentials_by_email(self, correo: str) -> StoredCredentials | None:
        statement = (
            select(
                usuarios.c.id,
                usuarios.c.password_hash,
                usuarios.c.estado,
                roles.c.nombre.label("rol_nombre"),
            )
            .select_from(usuarios.join(roles, usuarios.c.rol_id == roles.c.id))
            .where(usuarios.c.correo == correo)
        )
        try:
            with self._engine.connect() as connection:
                row = connection.execute(statement).mappings().one_or_none()
        except SQLAlchemyError as exc:
            raise _database_unavailable("find_credentials_by_email") from exc
        if row is None:
            return None
        return _to_credentials(row)

    def find_customer(self, user_id: int) -> CustomerProfile | None:
        statement = select(usuarios.c.id, usuarios.c.nombre, usuarios.c.correo).where(
            usuarios.c.id == user_id
        )
        try:
            with self._engine.connect() as connection:
                row = connection.execute(statement).mappings().one_or_none()
        except SQLAlchemyError as exc:
            raise _database_unavailable("find_customer") from exc
        if row is None:
            return None
        return CustomerProfile(
            user_id=int(row["id"]), nombre=str(row["nombre"]), correo=str(row["correo"])
        )


class UnavailableUserRepository:
    """Repositorio sustituto cuando no hay DATABASE_URL: responde 503 controlado."""

    def find_role_id(self, nombre: str) -> int | None:
        raise DependencyUnavailableError("Base de datos no configurada")

    def insert_user(self, *, nombre: str, correo: str, password_hash: str, rol_id: int) -> int:
        raise DependencyUnavailableError("Base de datos no configurada")

    def find_credentials_by_email(self, correo: str) -> StoredCredentials | None:
        raise DependencyUnavailableError("Base de datos no configurada")

    def find_customer(self, user_id: int) -> CustomerProfile | None:
        raise DependencyUnavailableError("Base de datos no configurada")


def _to_credentials(row: Any) -> StoredCredentials:
    return StoredCredentials(
        user_id=int(row["id"]),
        password_hash=str(row["password_hash"]),
        estado=str(row["estado"]),
        rol_nombre=str(row["rol_nombre"]),
    )


def _violates(error: IntegrityError, constraint: str) -> bool:
    diagnostics = getattr(error.orig, "diag", None)
    return getattr(diagnostics, "constraint_name", None) == constraint


def _database_unavailable(operation: str) -> DependencyUnavailableError:
    logger.error("Fallo de base de datos", extra={"operation": operation})
    return DependencyUnavailableError("Base de datos no disponible temporalmente")
