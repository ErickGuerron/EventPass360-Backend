"""Categorías por la API HTTP: CRUD, nombre único, baja lógica y autorización de escritura."""

from __future__ import annotations

from tests.unit.fakes import FakeWorld
from tests.unit.support import bearer, build_client


def admin(make_token):
    return bearer(make_token(role="ADMIN"))


def cliente(make_token):
    return bearer(make_token(role="CLIENTE"))


def test_admin_creates_category_as_active(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)

    response = client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    assert response.status_code == 201
    assert response.get_json() == {
        "id": 1,
        "nombre": "Música",
        "estado": "ACTIVO",
        "theme_key": None,
    }
    assert len(world.categories.rows) == 1


def test_admin_creates_category_with_theme_key(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)

    response = client.post(
        "/api/categorias",
        json={"nombre": "Festivales", "theme_key": "sunset_horizon"},
        headers=admin(make_token),
    )

    assert response.status_code == 201
    assert response.get_json()["theme_key"] == "sunset_horizon"


def test_unknown_theme_key_is_400_and_stores_nothing(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)

    response = client.post(
        "/api/categorias",
        json={"nombre": "Deporte", "theme_key": "neon_rosa"},
        headers=admin(make_token),
    )

    assert response.status_code == 400
    assert world.categories.rows == {}


def test_patch_sets_and_clears_theme_key(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    client.post(
        "/api/categorias",
        json={"nombre": "Cultura", "theme_key": "electric_night"},
        headers=admin(make_token),
    )

    cleared = client.patch("/api/categorias/1", json={"theme_key": None}, headers=admin(make_token))

    assert cleared.status_code == 200
    assert cleared.get_json()["theme_key"] is None


def test_duplicate_name_is_409_and_stores_nothing_new(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    response = client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    assert response.status_code == 409
    assert response.get_json()["code"] == "CONFLICT"
    assert len(world.categories.rows) == 1


def test_blank_or_too_long_name_is_400_without_effects(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)

    blank = client.post("/api/categorias", json={"nombre": "   "}, headers=admin(make_token))
    long_name = client.post("/api/categorias", json={"nombre": "x" * 81}, headers=admin(make_token))

    assert blank.status_code == 400
    assert long_name.status_code == 400
    assert world.categories.rows == {}


def test_missing_category_is_404(service_env, make_token):
    response = build_client(service_env, FakeWorld()).get(
        "/api/categorias/99", headers=cliente(make_token)
    )

    assert response.status_code == 404
    assert response.get_json()["code"] == "NOT_FOUND"


def test_cliente_can_read_list_with_pagination(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    for name in ("Música", "Deporte", "Tecnología"):
        client.post("/api/categorias", json={"nombre": name}, headers=admin(make_token))

    response = client.get("/api/categorias?page=2&page_size=2", headers=cliente(make_token))

    body = response.get_json()
    assert response.status_code == 200
    assert body["total"] == 3
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert [item["nombre"] for item in body["items"]] == ["Tecnología"]
    assert body["has_next"] is False


def test_page_size_above_maximum_is_400(service_env, make_token):
    response = build_client(service_env, FakeWorld()).get(
        "/api/categorias?page_size=500", headers=cliente(make_token)
    )

    assert response.status_code == 400


def test_patch_renames_and_rejects_unknown_fields_and_empty_bodies(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    renamed = client.patch(
        "/api/categorias/1", json={"nombre": "Música en vivo"}, headers=admin(make_token)
    )
    unknown = client.patch("/api/categorias/1", json={"id": 9}, headers=admin(make_token))
    empty = client.patch("/api/categorias/1", json={}, headers=admin(make_token))

    assert renamed.status_code == 200
    assert renamed.get_json()["nombre"] == "Música en vivo"
    assert unknown.status_code == 400
    assert empty.status_code == 400
    assert world.categories.rows[1].nombre == "Música en vivo"


def test_patch_to_name_of_another_category_is_409(service_env, make_token):
    client = build_client(service_env, FakeWorld())
    client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))
    client.post("/api/categorias", json={"nombre": "Deporte"}, headers=admin(make_token))

    response = client.patch(
        "/api/categorias/2", json={"nombre": "Música"}, headers=admin(make_token)
    )

    assert response.status_code == 409


def test_delete_is_logical_204_and_category_stays_referenceable(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    deleted = client.delete("/api/categorias/1", headers=admin(make_token))
    fetched = client.get("/api/categorias/1", headers=cliente(make_token))

    assert deleted.status_code == 204
    assert deleted.get_data() == b""
    assert fetched.status_code == 200
    assert fetched.get_json()["estado"] == "INACTIVO"


def test_write_endpoints_reject_cliente_with_403_and_change_nothing(service_env, make_token):
    world = FakeWorld()
    client = build_client(service_env, world)
    admin(make_token)
    client.post("/api/categorias", json={"nombre": "Música"}, headers=admin(make_token))

    patched = client.patch(
        "/api/categorias/1", json={"nombre": "Otra"}, headers=cliente(make_token)
    )
    deleted = client.delete("/api/categorias/1", headers=cliente(make_token))

    assert patched.status_code == 403
    assert deleted.status_code == 403
    assert world.categories.rows[1].nombre == "Música"
    assert world.categories.rows[1].estado == "ACTIVO"
