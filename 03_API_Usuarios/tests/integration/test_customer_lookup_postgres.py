"""Consulta de datos de contacto de cliente contra PostgreSQL real. Requiere TEST_DATABASE_URL.

Crea usuarios con correos únicos en cada ejecución. La base debe ser desechable.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from src.infrastructure.persistence.user_repository import SqlAlchemyUserRepository

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="TEST_DATABASE_URL no configurada: no hay PostgreSQL de pruebas disponible",
    ),
]


@pytest.fixture(scope="module")
def repository():
    engine = create_engine(TEST_DATABASE_URL, future=True)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO eventpass.roles (nombre) VALUES ('CLIENTE') ON CONFLICT DO NOTHING")
        )
    yield SqlAlchemyUserRepository(engine)
    engine.dispose()


def test_find_customer_returns_name_and_email_without_credentials(repository):
    correo = f"cliente-{uuid.uuid4().hex[:10]}@example.com"
    user_id = repository.insert_user(
        nombre="Ana López",
        correo=correo,
        password_hash="hash-secreto",
        rol_id=repository.find_role_id("CLIENTE"),
    )

    profile = repository.find_customer(user_id)

    assert profile is not None
    assert profile.user_id == user_id
    assert profile.nombre == "Ana López"
    assert profile.correo == correo
    assert not hasattr(profile, "password_hash")


def test_find_customer_returns_none_for_unknown_user(repository):
    assert repository.find_customer(999_999_999) is None
