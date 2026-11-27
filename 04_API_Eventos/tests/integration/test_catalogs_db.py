"""Catálogos contra PostgreSQL real: CRUD HTTP, unicidad por BD, baja lógica y FK de compras."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from eventpass_common.config import load_service_settings
from eventpass_common.errors import ConflictError
from sqlalchemy import text
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app
from src.infrastructure.persistence.categories_repository import PostgresCategoryRepository
from src.infrastructure.persistence.database import Database
from src.infrastructure.persistence.tables import categorias
from src.infrastructure.persistence.ticket_types_repository import PostgresTicketTypeRepository

from tests.integration.support import TEST_DATABASE_URL, requires_database

pytestmark = [pytest.mark.integration, requires_database]


@pytest.fixture
def client(service_env):
    env = {**service_env, "DATABASE_URL": TEST_DATABASE_URL}
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=env)
    return create_app(settings, env=env).test_client()


@pytest.fixture
def admin(make_token):
    return {"Authorization": f"Bearer {make_token(role='ADMIN')}"}


@pytest.fixture
def category_cleanup(engine, run_id):
    yield
    with engine.begin() as connection:
        connection.execute(categorias.delete().where(categorias.c.nombre.like(f"cat-{run_id}%")))


def test_category_crud_over_http_with_duplicate_and_logical_delete(
    client, admin, run_id, category_cleanup
):
    name = f"cat-{run_id}-rock"

    created = client.post("/api/categorias", json={"nombre": name}, headers=admin)
    duplicate = client.post("/api/categorias", json={"nombre": name}, headers=admin)
    deleted = client.delete(f"/api/categorias/{created.get_json()['id']}", headers=admin)
    fetched = client.get(
        f"/api/categorias/{created.get_json()['id']}",
        headers={"Authorization": admin["Authorization"]},
    )

    assert created.status_code == 201
    assert duplicate.status_code == 409
    assert deleted.status_code == 204
    assert fetched.get_json()["estado"] == "INACTIVO"


def test_unique_constraint_in_database_is_mapped_to_409(database, run_id, category_cleanup):
    repository = PostgresCategoryRepository(database)
    repository.insert(f"cat-{run_id}-unica", "ACTIVO")

    with pytest.raises(ConflictError):
        repository.insert(f"cat-{run_id}-unica", "ACTIVO")


@pytest.fixture
def purchase_reference(engine, catalog, run_id):
    """Compra mínima con detalle que referencia un tipo de entrada: activa la FK RESTRICT."""
    created: dict[str, int] = {}
    with engine.begin() as connection:
        rol_id = connection.execute(
            text("INSERT INTO eventpass.roles (nombre) VALUES (:n) RETURNING id"),
            {"n": f"ROL_TEST_{run_id}"},
        ).scalar_one()
        usuario_id = connection.execute(
            text(
                "INSERT INTO eventpass.usuarios (rol_id, nombre, correo, password_hash) "
                "VALUES (:r, 'Prueba', :c, 'hash-ficticio') RETURNING id"
            ),
            {"r": rol_id, "c": f"prueba-{run_id}@example.com"},
        ).scalar_one()
        created["compra_id"] = connection.execute(
            text(
                "INSERT INTO eventpass.compras (usuario_id, solicitud_id, hash_solicitud, "
                "subtotal, descuento, base_imponible, iva, total, estado) "
                "VALUES (:u, :s, :h, 0, 0, 0, 0, 0, 'PENDIENTE') RETURNING id"
            ),
            {"u": usuario_id, "s": str(uuid.uuid4()), "h": "0" * 64},
        ).scalar_one()
        created["rol_id"] = rol_id
        created["usuario_id"] = usuario_id
    yield created
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM eventpass.detalle_compra WHERE compra_id = :c"),
            {"c": created["compra_id"]},
        )
        connection.execute(
            text("DELETE FROM eventpass.compras WHERE id = :c"), {"c": created["compra_id"]}
        )
        connection.execute(
            text("DELETE FROM eventpass.usuarios WHERE id = :u"), {"u": created["usuario_id"]}
        )
        connection.execute(
            text("DELETE FROM eventpass.roles WHERE id = :r"), {"r": created["rol_id"]}
        )


def test_ticket_type_http_flow_with_duplicate_and_fk_protected_delete(
    engine, database, client, admin, catalog, purchase_reference
):
    body = {"evento_id": catalog["evento_id"], "tipo": "General", "precio": "25.00", "stock": 5}

    created = client.post("/api/tipos-entrada", json=body, headers=admin)
    duplicate = client.post("/api/tipos-entrada", json=body, headers=admin)
    ticket_id = created.get_json()["id"]
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO eventpass.detalle_compra (compra_id, tipo_entrada_id, evento_nombre, "
                "tipo_nombre, cantidad, precio_unitario) VALUES (:c, :t, 'e', 'General', 1, 25)"
            ),
            {"c": purchase_reference["compra_id"], "t": ticket_id},
        )
    referenced_delete = client.delete(f"/api/tipos-entrada/{ticket_id}", headers=admin)
    still_there = client.get(f"/api/tipos-entrada/{ticket_id}", headers=admin)

    assert created.status_code == 201
    assert created.get_json()["precio"] == "25.00"
    assert duplicate.status_code == 409
    assert referenced_delete.status_code == 409
    assert still_there.status_code == 200


def test_ticket_type_unique_constraint_in_database_is_mapped_to_409(engine, catalog):
    repository = PostgresTicketTypeRepository(Database(engine))
    values = {
        "evento_id": catalog["evento_id"],
        "tipo": "Unico",
        "precio": Decimal("10.00"),
        "stock": 1,
    }
    repository.insert(values)

    with pytest.raises(ConflictError):
        repository.insert(values)
