"""Eventos por la API HTTP: CRUD, búsqueda, filtro por categoría y baja lógica."""

from __future__ import annotations

from tests.unit.fakes import FakeWorld
from tests.unit.support import bearer, build_client

FECHA = "2026-12-01T20:00:00Z"


def _body(**overrides):
    body = {
        "categoria_id": 1,
        "nombre": "Rock Fest",
        "descripcion": "Festival de rock",
        "lugar": "Estadio Central",
        "fecha": FECHA,
        "imagen_url": "https://cdn.example.com/rock.png",
    }
    body.update(overrides)
    return body


def _world_with_category(estado: str = "ACTIVO") -> FakeWorld:
    world = FakeWorld()
    world.categories.insert("Música", estado)
    return world


def test_admin_creates_active_event_and_returns_fecha_with_offset(service_env, make_token):
    world = _world_with_category()
    client = build_client(service_env, world)

    response = client.post("/api/eventos", json=_body(), headers=bearer(make_token(role="ADMIN")))

    body = response.get_json()
    assert response.status_code == 201
    assert body["estado"] == "ACTIVO"
    assert body["fecha"] == "2026-12-01T20:00:00+00:00"
    assert body["imagen_url"] == "https://cdn.example.com/rock.png"
    assert len(world.events.rows) == 1


def test_event_requires_active_category_otherwise_400_without_effects(service_env, make_token):
    world = _world_with_category(estado="INACTIVO")
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))

    inactive = client.post("/api/eventos", json=_body(), headers=admin)
    missing = client.post("/api/eventos", json=_body(categoria_id=99), headers=admin)

    assert inactive.status_code == 400
    assert missing.status_code == 400
    assert world.events.rows == {}


def test_event_rejects_naive_date_and_unknown_fields(service_env, make_token):
    world = _world_with_category()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))

    naive = client.post("/api/eventos", json=_body(fecha="2026-12-01T20:00:00"), headers=admin)
    unknown = client.post("/api/eventos", json=_body(precio="1.00"), headers=admin)

    assert naive.status_code == 400
    assert unknown.status_code == 400
    assert world.events.rows == {}


def test_list_filters_by_category_and_name_search_without_wildcards(service_env, make_token):
    world = _world_with_category()
    world.categories.insert("Deporte", "ACTIVO")
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(nombre="Rock Fest"), headers=admin)
    client.post("/api/eventos", json=_body(nombre="Rock Lento", categoria_id=2), headers=admin)

    by_category = client.get(
        "/api/eventos?categoria_id=2", headers=bearer(make_token(role="CLIENTE"))
    )
    by_name = client.get("/api/eventos?q=rock%20fe", headers=bearer(make_token()))
    wildcard = client.get("/api/eventos?q=%25", headers=bearer(make_token()))

    assert [e["nombre"] for e in by_category.get_json()["items"]] == ["Rock Lento"]
    assert [e["nombre"] for e in by_name.get_json()["items"]] == ["Rock Fest"]
    assert wildcard.get_json()["total"] == 0


def test_missing_event_is_404_and_bad_category_filter_is_400(service_env, make_token):
    client = build_client(service_env, _world_with_category())

    missing = client.get("/api/eventos/42", headers=bearer(make_token()))
    bad_filter = client.get("/api/eventos?categoria_id=abc", headers=bearer(make_token()))

    assert missing.status_code == 404
    assert bad_filter.status_code == 400


def test_patch_to_inactive_category_is_400_and_leaves_event_unchanged(service_env, make_token):
    world = _world_with_category()
    world.categories.insert("Viejo", "INACTIVO")
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(), headers=admin)

    response = client.patch("/api/eventos/1", json={"categoria_id": 2}, headers=admin)

    assert response.status_code == 400
    assert world.events.rows[1].categoria_id == 1


def test_patch_updates_allowed_fields(service_env, make_token):
    world = _world_with_category()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(), headers=admin)

    response = client.patch("/api/eventos/1", json={"lugar": "Arena Norte"}, headers=admin)

    assert response.status_code == 200
    assert response.get_json()["lugar"] == "Arena Norte"


def test_delete_event_is_logical_204(service_env, make_token):
    world = _world_with_category()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(), headers=admin)

    deleted = client.delete("/api/eventos/1", headers=admin)
    fetched = client.get("/api/eventos/1", headers=bearer(make_token()))

    assert deleted.status_code == 204
    assert fetched.get_json()["estado"] == "INACTIVO"


def test_cliente_cannot_create_or_delete_events(service_env, make_token):
    world = _world_with_category()
    client = build_client(service_env, world)
    admin = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(), headers=admin)
    cliente = bearer(make_token(role="CLIENTE"))

    created = client.post("/api/eventos", json=_body(nombre="Otro"), headers=cliente)
    deleted = client.delete("/api/eventos/1", headers=cliente)

    assert created.status_code == 403
    assert deleted.status_code == 403
    assert world.events.rows[1].estado == "ACTIVO"
