"""Fixtures de integración con PostgreSQL real.

TEST_DATABASE_URL debe apuntar a una base DESECHABLE con el esquema de 01_BaseDatos ya aplicado
(alembic upgrade head) y con un rol que pueda insertar roles, usuarios y compras de prueba: la
compra padre pertenece a Compras y el rol de Facturación no tiene INSERT sobre esas tablas.
Sin la variable, las pruebas se omiten con motivo.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

ENV_VAR = "TEST_DATABASE_URL"


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get(ENV_VAR, "").strip()
    if not url:
        pytest.skip(f"{ENV_VAR} no configurada: se omiten pruebas de integración con PostgreSQL")
    return url


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    # Siembra y limpieza con el rol propietario (TEST_ADMIN_DATABASE_URL); sin ella, el de servicio.
    admin_url = os.environ.get("TEST_ADMIN_DATABASE_URL", "").strip() or database_url
    created = create_engine(admin_url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    yield created
    created.dispose()


@pytest.fixture
def create_purchase(engine: Engine) -> Iterator[Callable[[], tuple[int, int]]]:
    """Crea usuario y compra ficticios; devuelve (compra_id, usuario_id) y limpia al final."""
    created_users: list[int] = []

    def create() -> tuple[int, int]:
        tag = uuid.uuid4().hex
        with engine.begin() as connection:
            role_id = connection.execute(
                text(
                    "INSERT INTO eventpass.roles (nombre) VALUES ('CLIENTE') "
                    "ON CONFLICT (nombre) DO UPDATE SET nombre = EXCLUDED.nombre RETURNING id"
                )
            ).scalar_one()
            user_id = connection.execute(
                text(
                    "INSERT INTO eventpass.usuarios (rol_id, nombre, correo, password_hash) "
                    "VALUES (:rol, 'Prueba', :correo, 'hash-ficticio') RETURNING id"
                ),
                {"rol": role_id, "correo": f"prueba-{tag}@example.test"},
            ).scalar_one()
            compra_id = connection.execute(
                text(
                    "INSERT INTO eventpass.compras (usuario_id, solicitud_id, hash_solicitud, "
                    "subtotal, descuento, base_imponible, iva, total, estado) "
                    "VALUES (:usuario, :solicitud, :hash, 75, 3.75, 71.25, 10.69, 81.94, "
                    "'STOCK_DESCONTADO') RETURNING id"
                ),
                {"usuario": user_id, "solicitud": str(uuid.uuid4()), "hash": tag + tag},
            ).scalar_one()
        created_users.append(user_id)
        return compra_id, user_id

    yield create

    with engine.begin() as connection:
        for user_id in created_users:
            connection.execute(
                text(
                    "DELETE FROM eventpass.facturas WHERE compra_id IN "
                    "(SELECT id FROM eventpass.compras WHERE usuario_id = :usuario)"
                ),
                {"usuario": user_id},
            )
            connection.execute(
                text("DELETE FROM eventpass.compras WHERE usuario_id = :usuario"),
                {"usuario": user_id},
            )
            connection.execute(
                text("DELETE FROM eventpass.usuarios WHERE id = :usuario"),
                {"usuario": user_id},
            )
