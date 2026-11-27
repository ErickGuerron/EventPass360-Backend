"""Coordenadas de eventos (latitud/longitud) por la API HTTP: par obligatorio y rangos válidos."""

from __future__ import annotations

from tests.unit.fakes import FakeWorld
from tests.unit.support import bearer, build_client

FECHA = "2026-12-01T20:00:00Z"


def _body(**overrides):
    body = {
        "categoria_id": 1,
        "nombre": "Mapa Fest",
        "lugar": "Plaza Mayor",
        "fecha": FECHA,
    }
    body.update(overrides)
    return body


def _client_with_category(service_env):
    world = FakeWorld()
    world.categories.insert("Música", "ACTIVO")
    return world, build_client(service_env, world)


def test_event_stores_and_returns_coordinates(service_env, make_token):
    world, client = _client_with_category(service_env)

    response = client.post(
        "/api/eventos",
        json=_body(latitud="-0.180653", longitud=-78.467834),
        headers=bearer(make_token(role="ADMIN")),
    )

    assert response.status_code == 201
    assert response.get_json()["latitud"] == -0.180653
    assert response.get_json()["longitud"] == -78.467834


def test_event_without_coordinates_returns_null_pair(service_env, make_token):
    _, client = _client_with_category(service_env)

    response = client.post("/api/eventos", json=_body(), headers=bearer(make_token(role="ADMIN")))

    assert response.get_json()["latitud"] is None
    assert response.get_json()["longitud"] is None


def test_single_coordinate_is_400_and_stores_nothing(service_env, make_token):
    world, client = _client_with_category(service_env)

    response = client.post(
        "/api/eventos", json=_body(latitud=10.5), headers=bearer(make_token(role="ADMIN"))
    )

    assert response.status_code == 400
    assert world.events.rows == {}


def test_out_of_range_latitude_is_400(service_env, make_token):
    world, client = _client_with_category(service_env)

    response = client.post(
        "/api/eventos",
        json=_body(latitud=91, longitud=0),
        headers=bearer(make_token(role="ADMIN")),
    )

    assert response.status_code == 400
    assert world.events.rows == {}


def test_boolean_coordinate_is_400(service_env, make_token):
    _, client = _client_with_category(service_env)

    response = client.post(
        "/api/eventos",
        json=_body(latitud=True, longitud=0),
        headers=bearer(make_token(role="ADMIN")),
    )

    assert response.status_code == 400


def test_patch_clears_coordinates_with_both_null(service_env, make_token):
    _, client = _client_with_category(service_env)
    headers = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(latitud=10, longitud=20), headers=headers)

    cleared = client.patch(
        "/api/eventos/1", json={"latitud": None, "longitud": None}, headers=headers
    )

    assert cleared.status_code == 200
    assert cleared.get_json()["latitud"] is None
    assert cleared.get_json()["longitud"] is None


def test_patch_with_only_one_coordinate_is_400(service_env, make_token):
    _, client = _client_with_category(service_env)
    headers = bearer(make_token(role="ADMIN"))
    client.post("/api/eventos", json=_body(latitud=10, longitud=20), headers=headers)

    response = client.patch("/api/eventos/1", json={"latitud": 11}, headers=headers)

    assert response.status_code == 400
