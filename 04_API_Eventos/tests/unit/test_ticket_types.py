"""Tipos de entrada por la API: precio Decimal como cadena, stock no negativo, unicidad y FK."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from tests.unit.fakes import FakeWorld
from tests.unit.support import bearer, build_client


def _world() -> FakeWorld:
    world = FakeWorld()
    category = world.categories.insert("Música", "ACTIVO")
    world.events.insert(
        {
            "categoria_id": category.id,
            "nombre": "Rock Fest",
            "descripcion": "",
            "lugar": "Estadio",
            "fecha": dt.datetime(2026, 12, 1, 20, tzinfo=dt.timezone.utc),
            "imagen_url": None,
            "estado": "ACTIVO",
        }
    )
    return world


def _entrada(**overrides):
    body = {"evento_id": 1, "tipo": "General", "precio": "25.00", "stock": 100}
    body.update(overrides)
    return body


def test_admin_creates_ticket_type_with_decimal_price_as_string(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)

    response = client.post(
        "/api/tipos-entrada", json=_entrada(), headers=bearer(make_token(role="ADMIN"))
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "id": 1,
        "evento_id": 1,
        "tipo": "General",
        "precio": "25.00",
        "stock": 100,
    }
    assert world.ticket_types.rows[1].precio == Decimal("25.00")


def test_invalid_price_and_stock_are_400_without_effects(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))

    invalids = [
        _entrada(precio=25.5),
        _entrada(precio="-1.00"),
        _entrada(precio="1.005"),
        _entrada(stock=-1),
        _entrada(stock="3"),
        _entrada(stock=1.5),
    ]
    statuses = [
        client.post("/api/tipos-entrada", json=b, headers=admin).status_code for b in invalids
    ]

    assert statuses == [400] * len(invalids)
    assert world.ticket_types.rows == {}


def test_duplicate_type_for_same_event_is_409(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/tipos-entrada", json=_entrada(), headers=admin)

    response = client.post("/api/tipos-entrada", json=_entrada(precio="30.00"), headers=admin)

    assert response.status_code == 409
    assert len(world.ticket_types.rows) == 1


def test_ticket_type_requires_existing_active_event(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))

    response = client.post("/api/tipos-entrada", json=_entrada(evento_id=9), headers=admin)

    assert response.status_code == 400
    assert world.ticket_types.rows == {}


def test_patch_changes_stock_but_not_event_reference(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/tipos-entrada", json=_entrada(), headers=admin)

    stock = client.patch("/api/tipos-entrada/1", json={"stock": 5}, headers=admin)
    moved = client.patch("/api/tipos-entrada/1", json={"evento_id": 2}, headers=admin)

    assert stock.status_code == 200
    assert stock.get_json()["stock"] == 5
    assert moved.status_code == 400
    assert world.ticket_types.rows[1].evento_id == 1


def test_list_by_event_and_event_entries_endpoint(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/tipos-entrada", json=_entrada(), headers=admin)
    client.post(
        "/api/tipos-entrada", json=_entrada(tipo="VIP", precio="60.00", stock=30), headers=admin
    )
    cliente = bearer(make_token(role="CLIENTE"))

    listed = client.get("/api/tipos-entrada?evento_id=1", headers=cliente)
    entries = client.get("/api/eventos/1/entradas", headers=cliente)
    missing_event = client.get("/api/eventos/77/entradas", headers=cliente)
    bad_filter = client.get("/api/tipos-entrada?evento_id=0", headers=cliente)

    assert listed.get_json()["total"] == 2
    assert [t["tipo"] for t in entries.get_json()["items"]] == ["General", "VIP"]
    assert entries.get_json()["items"][1]["precio"] == "60.00"
    assert missing_event.status_code == 404
    assert bad_filter.status_code == 400


def test_delete_unreferenced_type_is_204_and_referenced_type_is_409(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/tipos-entrada", json=_entrada(), headers=admin)
    client.post("/api/tipos-entrada", json=_entrada(tipo="VIP"), headers=admin)
    world.ticket_types.referenced_ids.add(2)

    free = client.delete("/api/tipos-entrada/1", headers=admin)
    referenced = client.delete("/api/tipos-entrada/2", headers=admin)

    assert free.status_code == 204
    assert referenced.status_code == 409
    assert 2 in world.ticket_types.rows


def test_cliente_cannot_write_ticket_types(service_env, make_token):
    world = _world()
    client = build_client(service_env, world)

    response = client.post(
        "/api/tipos-entrada", json=_entrada(), headers=bearer(make_token(role="CLIENTE"))
    )

    assert response.status_code == 403
    assert world.ticket_types.rows == {}
